<?php
declare(strict_types=1);

/**
 * Sitemaps, lus dans data/sitemap-paths.json (écrit par scripts/export-data.ts) :
 *   /sitemap.xml                index : un sitemap par type de page, chacun daté par son contenu le plus récent
 *   /sitemap-<section>.xml      pages, riders, competitions, equipment, guides
 * Chaque URL porte sa date de dernière modification réelle (dernière édition Notion derrière la page) quand
 * elle est connue, et ses images principales. Lecture seule.
 */

const RF_SITEMAP_SECTIONS = ['pages', 'riders', 'competitions', 'equipment', 'guides'];

header('Content-Type: application/xml; charset=utf-8');
header('Cache-Control: public, max-age=3600');
header('X-Robots-Tag: noindex');

function rf_xml(string $s): string
{
    return htmlspecialchars($s, ENT_XML1 | ENT_QUOTES, 'UTF-8');
}

/** Date W3C valide seulement (le JSON vient de l'export, mais rien d'invalide ne doit partir chez Google). */
function rf_lastmod(mixed $value): ?string
{
    return is_string($value) && preg_match('/^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2}))?$/', $value) ? $value : null;
}

$data = json_decode((string) @file_get_contents(__DIR__ . '/data/sitemap-paths.json'), true);
$sections = is_array($data) && is_array($data['sections'] ?? null) ? $data['sections'] : null;
if ($sections === null) {
    http_response_code(503);
    echo '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>';
    exit;
}
$site = rtrim((string) ($data['site'] ?? 'https://ridersfanatics.com'), '/');
$part = $_GET['part'] ?? '';

/** @return list<array{path:string,lastmod:?string,images:list<string>}> */
function rf_entries(mixed $rows): array
{
    $out = [];
    foreach (is_array($rows) ? $rows : [] as $row) {
        $path = is_array($row) ? ($row['path'] ?? null) : null;
        if (!is_string($path) || !preg_match('#^/[a-z0-9/-]*$#', $path)) {
            continue;
        }
        $images = array_values(array_filter(
            is_array($row['images'] ?? null) ? $row['images'] : [],
            static fn ($src): bool => is_string($src) && str_starts_with($src, '/') && !str_starts_with($src, '//')
        ));
        $out[$path] = ['path' => $path, 'lastmod' => rf_lastmod($row['lastmod'] ?? null), 'images' => $images];
    }
    return array_values($out);
}

echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";

if (!is_string($part) || $part === '') {
    echo '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    foreach (RF_SITEMAP_SECTIONS as $name) {
        $entries = rf_entries($sections[$name] ?? null);
        if (!$entries) {
            continue;
        }
        $dates = array_filter(array_column($entries, 'lastmod'));
        rsort($dates);
        echo '<sitemap><loc>' . rf_xml($site . '/sitemap-' . $name . '.xml') . '</loc>'
            . ($dates ? '<lastmod>' . rf_xml($dates[0]) . '</lastmod>' : '') . "</sitemap>\n";
    }
    echo "</sitemapindex>\n";
    exit;
}

if (!in_array($part, RF_SITEMAP_SECTIONS, true)) {
    http_response_code(404);
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>' . "\n";
    exit;
}

$entries = rf_entries($sections[$part] ?? null);
// Guides : chaque langue annonce toutes les autres (hreflang), l'anglais par défaut.
$guides = [];
if ($part === 'guides') {
    foreach ($entries as $e) {
        $code = substr($e['path'], strlen('/guides/'));
        $guides[$code === 'zh-cn' ? 'zh-CN' : $code] = $e['path'];
    }
    if (isset($guides['en'])) {
        $guides['x-default'] = $guides['en'];
    }
}

echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'
    . ($guides ? ' xmlns:xhtml="http://www.w3.org/1999/xhtml"' : '') . ">\n";
foreach ($entries as $e) {
    echo '<url><loc>' . rf_xml($site . $e['path']) . '</loc>';
    if ($e['lastmod'] !== null) {
        echo '<lastmod>' . rf_xml($e['lastmod']) . '</lastmod>';
    }
    foreach ($guides as $hreflang => $path) {
        echo '<xhtml:link rel="alternate" hreflang="' . rf_xml($hreflang) . '" href="' . rf_xml($site . $path) . '"/>';
    }
    foreach ($e['images'] as $src) {
        echo '<image:image><image:loc>' . rf_xml($site . $src) . '</image:loc></image:image>';
    }
    echo "</url>\n";
}
echo "</urlset>\n";
