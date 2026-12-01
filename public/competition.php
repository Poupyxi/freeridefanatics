<?php
declare(strict_types=1);

/**
 * Sert /competitions/<id>, /competitions/<id>/standings et /competitions/<id>/rounds/<manche> avec une seule
 * coquille (competitions/template.html) et /data/competitions/<id>.json. Même principe que rider.php.
 */
define('RF_ENTRY', true);
require __DIR__ . '/_rf.php';

$slugRe = '/^[a-z0-9]+(?:-[a-z0-9]+)*$/';
$id = $_GET['id'] ?? '';
$view = $_GET['view'] ?? '';
$round = $_GET['round'] ?? '';
if (!is_string($id) || !preg_match($slugRe, $id) || $id === 'template' || $id === 'index'
    || !is_string($view) || !in_array($view, ['', 'standings', 'riders', 'rounds'], true)
    || !is_string($round) || ($view === 'rounds') !== ($round !== '') || ($round !== '' && !preg_match($slugRe, $round))) {
    rf_not_found();
}

$file = __DIR__ . '/data/competitions/' . $id . '.json';
$json = is_file($file) ? file_get_contents($file) : false;
$comp = is_string($json) ? json_decode($json, true) : null;
if (!is_array($comp) || !isset($comp['seo']) || !is_array($comp['seo'])) {
    rf_not_found();
}

$key = $view === '' ? 'overview' : ($view === 'rounds' ? 'round:' . $round : $view);
$seo = $comp['seo'][$key] ?? null;
if (!is_array($seo) || !isset($seo['title'], $seo['description'])) {
    rf_not_found();
}
$path = 'competitions/' . $id . ($view === 'rounds' ? '/rounds/' . $round : ($view === '' ? '' : '/' . $view));

// Pages de la prod : seule la vue demandée est injectée (les autres sont lues dans le JSON lors d'une navigation interne).
if (isset($comp['pages']) && is_array($comp['pages'])) {
    $pages = $comp['pages'];
    $keep = ['rounds' => new stdClass(), 'roundOrder' => $pages['roundOrder'] ?? []];
    if ($view === 'rounds') {
        $keep['rounds'] = [$round => $pages['rounds'][$round] ?? null];
    } else {
        $keep[$view === '' ? 'season' : $view] = $pages[$view === '' ? 'season' : $view] ?? null;
    }
    $comp['pages'] = $keep;
    $comp['pagesPartial'] = true;
}

$shell = __DIR__ . '/competitions/template.html';
rf_cache_headers($json . $key . (is_file($shell) ? (string) filemtime($shell) : ''));

echo rf_render($shell, [
    '__RF_TITLE__' => $seo['title'] . (empty($seo['absolute']) ? ' | RidersFanatics' : ''),
    '__RF_DESCRIPTION__' => $seo['description'],
    '__RF_IMAGE__' => rf_site() . '/img/og-default.png',
    '__RF_PATH__' => $path,
], [
    '@context' => 'https://schema.org',
    '@type' => 'CollectionPage',
    'name' => $seo['title'],
    'description' => $seo['description'],
    'url' => rf_site() . '/' . $path,
], $comp, $view === '' ? 'competition-detail-page' : ($view === 'standings' ? 'competition-standings-page' : ($view === 'riders' ? 'competition-riders-page' : 'competition-round-page')));
