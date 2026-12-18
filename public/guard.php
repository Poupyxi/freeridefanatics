<?php
declare(strict_types=1);

/**
 * Sert, derrière la garde anti-scraping (_guard.php), les fichiers statiques des données riders et des pages
 * équipement : /data/riders/<slug>.json, /equipment, /equipment/<cat> et leurs fragments de navigation Next (.txt).
 * Le .htaccess y renvoie ces adresses ; tout autre chemin répond 404. Ouvert avec ?trap=1 (lien piège), bannit l'IP.
 */
define('RF_ENTRY', true);
require __DIR__ . '/_rf.php';
require __DIR__ . '/_guard.php';

if (isset($_GET['trap'])) {
    rf_guard_trap();
    rf_not_found();
}

$path = $_GET['f'] ?? '';
if (!is_string($path) || !preg_match('#^(?:data/riders/(?!index\.json$)[a-z0-9]+(?:-[a-z0-9]+)*\.json|equipment(?:/[A-Za-z0-9_.!()$-]+)*)$#', $path) || str_contains($path, '..')) {
    rf_not_found();
}

$root = __DIR__;
$file = null;
foreach ([$path, $path . '.html'] as $candidate) {
    $real = realpath($root . '/' . $candidate);
    if ($real !== false && is_file($real) && str_starts_with($real, $root . '/') && preg_match('/\.(?:json|html|txt)$/', $real)) {
        $file = $real;
        break;
    }
}
if ($file === null) {
    rf_not_found();
}

$ext = pathinfo($file, PATHINFO_EXTENSION);
rf_guard(['json' => 'data', 'txt' => 'fragment'][$ext] ?? 'page');

$types = ['json' => 'application/json', 'html' => 'text/html; charset=utf-8', 'txt' => 'text/plain; charset=utf-8'];
header('Content-Type: ' . $types[$ext]);
// HTML : toujours revalidé, comme les pages servies par Apache ; données et fragments : 5 minutes.
$etag = '"' . md5($file . filemtime($file) . filesize($file)) . '"';
header('ETag: ' . $etag);
header('Cache-Control: ' . ($ext === 'html' ? 'public, max-age=0, must-revalidate' : 'public, max-age=300'));
if (($_SERVER['HTTP_IF_NONE_MATCH'] ?? '') === $etag) {
    http_response_code(304);
    exit;
}
header('Content-Length: ' . filesize($file));
readfile($file);
