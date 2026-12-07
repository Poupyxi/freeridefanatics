<?php
declare(strict_types=1);

/**
 * Aide partagée par rider.php et competition.php : remplit une coquille Next exportée (jetons __RF_*__),
 * injecte le JSON-LD et les données de la page. Fichier interne : inaccessible directement (voir .htaccess).
 */
if (!defined('RF_ENTRY')) {
    http_response_code(404);
    exit;
}

function rf_not_found(): never
{
    http_response_code(404);
    header('Content-Type: text/html; charset=utf-8');
    header('X-Robots-Tag: noindex');
    $page = __DIR__ . '/404.html';
    if (is_file($page)) {
        readfile($page);
    } else {
        echo '<!doctype html><title>Not found</title><h1>Not found</h1>';
    }
    exit;
}

function rf_attr(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/**
 * Next rejoue les métadonnées depuis son flux interne (self.__next_f.push) : le texte y est une chaîne JSON
 * imbriquée dans une chaîne JS, il y faut donc un échappement à deux niveaux. L'échappement HTML y apparaîtrait
 * tel quel (« &amp; ») dans document.title. Partout ailleurs (<title>, <meta>, <link>) : échappement HTML.
 */
function rf_flight_escape(string $raw): string
{
    $level2 = substr((string) json_encode($raw, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), 1, -1);
    return substr((string) json_encode($level2, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS), 1, -1);
}

function rf_site(): string
{
    $host = (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off' ? 'https://' : 'http://') . ($_SERVER['HTTP_HOST'] ?? 'ridersfanatics.com');
    return rtrim((string) (getenv('RF_SITE_URL') ?: $host), '/');
}

/** Envoie ETag + cache court ; répond 304 si le navigateur est à jour. */
function rf_cache_headers(string $seed): void
{
    $etag = '"' . md5($seed) . '"';
    header('ETag: ' . $etag);
    header('Cache-Control: public, max-age=300, must-revalidate');
    if (($_SERVER['HTTP_IF_NONE_MATCH'] ?? '') === $etag) {
        http_response_code(304);
        exit;
    }
}

/**
 * @param array<string,string> $values jeton => texte brut (ex. '__RF_TITLE__' => 'Loïc Bruni — setup')
 * @param mixed $ld    objet JSON-LD
 * @param mixed $data  données de la page, relues par le composant React (<script id="rf-data">)
 * @param array{src?:string,srcSet?:string,sizes?:string}|null $preloadImage image principale (LCP) à annoncer dès le <head>
 */
function rf_render(string $shellFile, array $values, mixed $ld, mixed $data, string $bodyClass = '', ?array $preloadImage = null): string
{
    $html = is_file($shellFile) ? file_get_contents($shellFile) : false;
    if (!is_string($html)) {
        rf_not_found();
    }

    // Next rend absolue une URL d'image de métadonnées (metadataBase) : « https://site/__RF_IMAGE__ ». Le jeton
    // reçoit déjà une URL absolue : on retire l'hôte ajouté par Next pour ne pas l'avoir deux fois.
    $html = (string) preg_replace('#https?://[A-Za-z0-9.:\[\]-]+/__RF_IMAGE__#', '__RF_IMAGE__', $html);

    $flight = [];
    foreach ($values as $token => $raw) {
        $flight[$token] = rf_flight_escape($raw);
    }
    $html = (string) preg_replace_callback(
        '#<script>self\.__next_f\.push\(.*?\)</script>#s',
        static fn (array $m): string => strtr($m[0], $flight),
        $html
    );
    $html = strtr($html, array_map('rf_attr', $values));
    $html = str_replace(' | RidersFanatics | RidersFanatics', ' | RidersFanatics', $html);

    $flags = JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT;
    $inject = '<script type="application/ld+json">' . json_encode($ld ?? new stdClass(), $flags) . '</script>'
        . '<script id="rf-data" type="application/json">' . json_encode($data, $flags) . '</script>';

    if ($bodyClass !== '' && preg_match('/^[a-z0-9 -]+$/', $bodyClass)) {
        // Classe de page d'origine sur <body> (le CSS la cible) : posée ici pour éviter un décalage à l'hydratation.
        $html = (string) preg_replace_callback('/<body(\s[^>]*)?>/i', static function (array $m) use ($bodyClass): string {
            $attrs = $m[1] ?? '';
            if (preg_match('/\sclass="([^"]*)"/i', $attrs)) {
                return '<body' . preg_replace('/\sclass="([^"]*)"/i', ' class="$1 ' . $bodyClass . '"', $attrs, 1) . '>';
            }
            return '<body class="' . $bodyClass . '"' . $attrs . '>';
        }, $html, 1);
    }

    // La page est rendue côté client : sans cet indice, la photo principale n'est demandée qu'après le JavaScript.
    // Seuls des chemins locaux sont acceptés (les données viennent de l'export, jamais de l'utilisateur).
    if ($preloadImage !== null && isset($preloadImage['src']) && str_starts_with((string) $preloadImage['src'], '/') && !str_starts_with((string) $preloadImage['src'], '//')) {
        $link = '<link rel="preload" as="image" fetchpriority="high" href="' . rf_attr((string) $preloadImage['src']) . '"';
        if (!empty($preloadImage['srcSet'])) {
            $link .= ' imagesrcset="' . rf_attr((string) $preloadImage['srcSet']) . '" imagesizes="' . rf_attr((string) ($preloadImage['sizes'] ?? '100vw')) . '"';
        }
        $link .= '>';
        $html = (string) preg_replace('/<head(\s[^>]*)?>/i', '$0' . str_replace(['\\', '$'], ['\\\\', '\\$'], $link), $html, 1);
    }

    $pos = stripos($html, '</head>');
    return $pos === false ? $inject . $html : substr_replace($html, $inject, $pos, 0);
}
