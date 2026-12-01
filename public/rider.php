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

$slug = $_GET['slug'] ?? '';
if (!is_string($slug) || !preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/', $slug) || in_array($slug, ['template', 'index'], true)) {
    rf_not_found();
}

$file = __DIR__ . '/data/riders/' . $slug . '.json';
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
