<?php
// Serveur de développement local : `npm run serve` (php -S). Reproduit les règles de public/.htaccess :
// URLs propres, /riders/<slug> -> rider.php, /competitions/... -> competition.php, sitemap(-<section>).xml -> sitemap.php.
// Ne sert qu'en local ; la production utilise Apache + .htaccess.
$root = realpath(__DIR__ . '/../out');
if ($root === false) { http_response_code(500); echo "Le dossier out/ n'existe pas : lancez d'abord `npm run build`.\n"; return true; }

$path = rtrim((string) parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH), '/') ?: '/';
$slug = '[a-z0-9]+(?:-[a-z0-9]+)*';

if (preg_match("#^/riders/(?!template$)($slug)$#", $path, $m)) { $_GET['slug'] = $m[1]; require $root . '/rider.php'; return true; }
if (preg_match("#^/competitions/(?!template$)($slug)$#", $path, $m)) { $_GET['id'] = $m[1]; require $root . '/competition.php'; return true; }
if (preg_match("#^/competitions/($slug)/standings$#", $path, $m)) { $_GET += ['id' => $m[1], 'view' => 'standings']; require $root . '/competition.php'; return true; }
if (preg_match("#^/competitions/($slug)/rounds/($slug)$#", $path, $m)) { $_GET += ['id' => $m[1], 'view' => 'rounds', 'round' => $m[2]]; require $root . '/competition.php'; return true; }
if (str_starts_with($path, '/hp/')) { $_GET['trap'] = '1'; require $root . '/guard.php'; return true; }
if (preg_match("#^/data/riders/(?!index\\.json$)($slug\\.json)$#", $path, $m) || preg_match('#^/equipment(?:/[^/]+)*$#', $path)) {
    $_GET['f'] = ltrim($path, '/'); require $root . '/guard.php'; return true;
}
if ($path === '/sitemap.xml') { require $root . '/sitemap.php'; return true; }
if (preg_match('#^/sitemap-(pages|riders|competitions|equipment|guides)\.xml$#', $path, $m)) { $_GET['part'] = $m[1]; require $root . '/sitemap.php'; return true; }
if (preg_match('#(^|/)(_rf\.php|_guard\.php|\.)#', $path)) { http_response_code(404); echo 'Not found'; return true; } // fichiers internes

$types = ['html' => 'text/html; charset=utf-8', 'js' => 'text/javascript', 'css' => 'text/css', 'json' => 'application/json', 'webp' => 'image/webp',
          'jpg' => 'image/jpeg', 'png' => 'image/png', 'svg' => 'image/svg+xml', 'txt' => 'text/plain; charset=utf-8', 'xml' => 'application/xml',
          'ico' => 'image/x-icon', 'woff2' => 'font/woff2'];
foreach ([$path, $path . '.html', $path . '/index.html'] as $candidate) {
    $file = $root . $candidate;
    if (is_file($file) && str_starts_with(realpath($file) ?: '', $root)) {
        $ext = strtolower(pathinfo($file, PATHINFO_EXTENSION));
        if ($ext === 'php') { return false; } // contact-submit.php, etc. : exécuté par php -S
        header('Content-Type: ' . ($types[$ext] ?? 'application/octet-stream'));
        header('Cache-Control: no-cache'); // en local, toujours la dernière version
        readfile($file);
        return true;
    }
}
http_response_code(404);
header('Content-Type: text/html; charset=utf-8');
readfile($root . '/404.html');
return true;
