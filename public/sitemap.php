<?php
declare(strict_types=1);

/** sitemap.xml dynamique : les riders viennent de data/riders/index.json, donc toujours à jour sans rebuild. */

header('Content-Type: application/xml; charset=utf-8');
header('Cache-Control: public, max-age=3600');

$paths = json_decode((string) @file_get_contents(__DIR__ . '/data/sitemap-paths.json'), true);
if (!is_array($paths)) {
    http_response_code(503);
    echo '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>';
    exit;
}
$site = rtrim((string) ($paths['site'] ?? 'https://ridersfanatics.com'), '/');

$index = json_decode((string) @file_get_contents(__DIR__ . '/data/riders/index.json'), true);
$riders = [];
if (is_array($index) && isset($index['riders']) && is_array($index['riders'])) {
    foreach ($index['riders'] as $row) {
        if (is_array($row) && isset($row['slug']) && preg_match('/^[a-z0-9-]+$/', (string) $row['slug'])) {
            $riders[] = '/riders/' . $row['slug'];
        }
    }
}
$static = array_merge($paths['static'] ?? [], $riders);
$guides = $paths['guides'] ?? [];
$langs = ['en' => 'en', 'fr' => 'fr', 'de' => 'de', 'es' => 'es', 'it' => 'it', 'pt' => 'pt', 'nl' => 'nl', 'pl' => 'pl', 'ja' => 'ja', 'zh-cn' => 'zh-CN'];

function e(string $s): string { return htmlspecialchars($s, ENT_XML1 | ENT_QUOTES, 'UTF-8'); }

echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">' . "\n";
foreach (array_unique($static) as $p) {
    echo '<url><loc>' . e($site . $p) . '</loc></url>' . "\n";
}
foreach ($guides as $g) {
    echo '<url><loc>' . e($site . $g) . '</loc>';
    foreach ($langs as $code => $hl) {
        echo '<xhtml:link rel="alternate" hreflang="' . e($hl) . '" href="' . e($site . '/guides/' . $code) . '"/>';
    }
    echo '<xhtml:link rel="alternate" hreflang="x-default" href="' . e($site . '/guides/en') . '"/></url>' . "\n";
}
echo '</urlset>' . "\n";
