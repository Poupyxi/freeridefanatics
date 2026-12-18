<?php
declare(strict_types=1);

/**
 * Sert /riders/<slug> à partir d'une coquille unique (riders/template.html, produite par `next build`).
 * Lit /data/riders/<slug>.json (publié par le pipeline : aucune page n'est générée par rider), remplace les
 * jetons __RF_*__ (titre, description, canonical, Open Graph), injecte le JSON-LD et les données du rider.
 * Lecture seule : aucun fichier n'est écrit.
 */
define('RF_ENTRY', true);
require __DIR__ . '/_rf.php';
require __DIR__ . '/_guard.php';
rf_guard(); // limite par IP contre l'aspiration fiche par fiche (moteurs de recherche vérifiés exemptés)

$slug = $_GET['slug'] ?? '';
if (!is_string($slug) || !preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/', $slug) || in_array($slug, ['template', 'index'], true)) {
    rf_not_found();
}

$file = __DIR__ . '/data/riders/' . $slug . '.json';
if (!is_file($file)) {
    // Notion a changé l'ordre du nom de certains riders (« gonzalo-gajdosech » est devenu « gajdosech-gonzalo ») :
    // l'ancienne adresse, encore connue de Google, renvoie en 301 vers la fiche actuelle au lieu d'un 404.
    $parts = explode('-', $slug);
    for ($k = 1; $k < count($parts); $k++) {
        $moved = implode('-', array_merge(array_slice($parts, $k), array_slice($parts, 0, $k)));
        if (is_file(__DIR__ . '/data/riders/' . $moved . '.json')) {
            header('Location: ' . rf_site() . '/riders/' . $moved, true, 301);
            exit;
        }
    }
}
$json = is_file($file) ? file_get_contents($file) : false;
$rider = is_string($json) ? json_decode($json, true) : null;
if (!is_array($rider) || !isset($rider['seo']['title'], $rider['seo']['description'])) {
    rf_not_found();
}

$shell = __DIR__ . '/riders/template.html';
rf_cache_headers($json . (is_file($shell) ? (string) filemtime($shell) : ''));

$image = (string) ($rider['seo']['image'] ?? '/img/og-default.png');
echo rf_render($shell, [
    '__RF_TITLE__' => $rider['seo']['title'] . (empty($rider['seo']['absolute']) ? ' | RidersFanatics' : ''),
    '__RF_DESCRIPTION__' => $rider['seo']['description'],
    '__RF_IMAGE__' => preg_match('#^https?://#', $image) ? $image : rf_site() . $image,
    '__RF_SLUG__' => $slug,
], $rider['seo']['ld'] ?? null, $rider, '', is_array($rider['hero'] ?? null) ? $rider['hero'] + ['sizes' => '(max-width: 800px) 100vw, 50vw'] : null);
