<?php
declare(strict_types=1);

/**
 * Garde anti-scraping des fiches riders et des pages équipement (hébergement mutualisé : ni Cloudflare, ni
 * fail2ban). Compte les requêtes par IP (par /64 en IPv6) dans des fenêtres minute / heure / jour et répond 429
 * au-delà. Les moteurs de recherche vérifiés (DNS inverse puis direct, jamais le seul user-agent) ne sont jamais
 * limités : l'indexation Google reste intacte. Une IP qui ouvre le lien piège (interdit dans robots.txt, que les
 * bons robots ne suivent pas) est bannie 24 h des pages protégées.
 * En cas de problème de stockage, la garde laisse passer : elle ne doit jamais casser le site.
 * Fichier interne : inaccessible directement (voir .htaccess).
 */
if (!defined('RF_ENTRY')) {
    http_response_code(404);
    exit;
}

/** Plafonds (en points) par fenêtre. Une page vue par un navigateur coûte 1 point. */
const RF_GUARD_LIMITS = ['m' => [60, 40], 'h' => [3600, 300], 'd' => [86400, 800]];
const RF_GUARD_BAN_SECONDS = 86400;

/** Robots d'indexation acceptés, avec les domaines que leur DNS inverse doit renvoyer. */
const RF_GUARD_CRAWLERS = [
    '/Googlebot|Google-InspectionTool|GoogleOther|Storebot-Google|AdsBot-Google|Mediapartners-Google|APIs-Google/i' => ['.googlebot.com', '.google.com'],
    '/bingbot|BingPreview|msnbot|adidxbot/i' => ['.search.msn.com'],
    '/Applebot/i' => ['.applebot.apple.com'],
];

function rf_guard_dir(): ?string
{
    static $dir = false;
    if ($dir !== false) {
        return $dir;
    }
    $host = preg_replace('/[^a-z0-9.-]/', '', strtolower((string) ($_SERVER['HTTP_HOST'] ?? 'site'))) ?: 'site';
    $candidates = array_filter([
        getenv('RF_GUARD_DIR') ?: null,
        dirname(__DIR__) . '/rf-guard/' . $host, // hors du dossier publié (/home/<compte>/rf-guard)
        sys_get_temp_dir() . '/rf-guard-' . $host,
    ]);
    foreach ($candidates as $c) {
        if ((is_dir($c) || @mkdir($c, 0700, true)) && is_writable($c)) {
            return $dir = $c;
        }
    }
    return $dir = null;
}

/** Clé de l'IP : adresse IPv4 complète, préfixe /64 en IPv6 (un abonné en reçoit souvent un entier). */
function rf_guard_ip_key(string $ip): string
{
    $bin = @inet_pton($ip);
    if ($bin === false) {
        return 'unknown';
    }
    if (strlen($bin) === 16) {
        $bin = substr($bin, 0, 8) . str_repeat("\0", 8);
    }
    return bin2hex($bin);
}

/** Lit, modifie et réécrit l'état d'une IP sous verrou. */
function rf_guard_update(string $key, callable $fn): ?array
{
    $dir = rf_guard_dir();
    if ($dir === null) {
        return null;
    }
    $fh = @fopen($dir . '/' . $key . '.json', 'c+');
    if ($fh === false) {
        return null;
    }
    try {
        if (!flock($fh, LOCK_EX)) {
            return null;
        }
        $raw = stream_get_contents($fh);
        $state = is_string($raw) && $raw !== '' ? json_decode($raw, true) : null;
        $state = $fn(is_array($state) ? $state : []);
        ftruncate($fh, 0);
        rewind($fh);
        fwrite($fh, (string) json_encode($state));
        fflush($fh);
        flock($fh, LOCK_UN);
        return $state;
    } finally {
        fclose($fh);
    }
}

/** Supprime de temps en temps les fichiers d'IP inactives depuis plus de 2 jours. */
function rf_guard_cleanup(): void
{
    $dir = rf_guard_dir();
    if ($dir === null || random_int(1, 500) !== 1) {
        return;
    }
    foreach (glob($dir . '/*.json') ?: [] as $f) {
        if (@filemtime($f) < time() - 2 * 86400) {
            @unlink($f);
        }
    }
}

/** Moteur de recherche vérifié : user-agent connu ET DNS inverse dans son domaine ET DNS direct qui revient à l'IP. */
function rf_guard_verified_crawler(string $ip, string $ua): bool
{
    $domains = null;
    foreach (RF_GUARD_CRAWLERS as $pattern => $d) {
        if (preg_match($pattern, $ua)) {
            $domains = $d;
            break;
        }
    }
    if ($domains === null) {
        return false;
    }
    $key = 'dns-' . rf_guard_ip_key($ip);
    $now = time();
    $cached = rf_guard_update($key, static fn (array $s): array => $s);
    if (isset($cached['until'], $cached['ok']) && $cached['until'] > $now) {
        return (bool) $cached['ok'];
    }
    $ok = false;
    $host = @gethostbyaddr($ip);
    if (is_string($host) && $host !== $ip) {
        $host = strtolower(rtrim($host, '.'));
        foreach ($domains as $suffix) {
            if (str_ends_with($host, $suffix)) {
                $forward = str_contains($ip, ':') ? array_column(@dns_get_record($host, DNS_AAAA) ?: [], 'ipv6') : (@gethostbynamel($host) ?: []);
                $ok = in_array(@inet_pton($ip), array_map(static fn ($a) => @inet_pton((string) $a), $forward), true);
                break;
            }
        }
    }
    // Un échec peut venir d'un DNS lent : on le retient 1 h seulement, une réussite 1 jour.
    rf_guard_update($key, static fn (): array => ['ok' => $ok, 'until' => $now + ($ok ? 86400 : 3600)]);
    return $ok;
}

/**
 * Poids d'une requête : 1 pour une page ouverte ou une fiche JSON lue par un navigateur ; 0,1 pour ce que le routeur
 * Next précharge en masse (fragments .txt, pages demandées par fetch() pour chaque lien visible) ; 4 pour un client
 * qui n'envoie pas les en-têtes d'un navigateur (script, outil).
 * @param string $kind 'page' (HTML), 'fragment' (.txt de navigation Next) ou 'data' (fiche JSON)
 */
function rf_guard_weight(string $kind): float
{
    $mode = strtolower((string) ($_SERVER['HTTP_SEC_FETCH_MODE'] ?? ''));
    $browser = !empty($_SERVER['HTTP_ACCEPT_LANGUAGE']) && ($mode !== '' || str_contains((string) ($_SERVER['HTTP_ACCEPT'] ?? ''), 'text/html'));
    if (!$browser) {
        return 4.0;
    }
    if ($kind === 'fragment' || ($kind === 'page' && $mode !== '' && $mode !== 'navigate')) {
        return 0.1;
    }
    return 1.0;
}

function rf_guard_deny(int $code, int $retryAfter): never
{
    http_response_code($code);
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Robots-Tag: noindex');
    header('Retry-After: ' . max(1, $retryAfter));
    echo '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        . '<title>Too many requests | RidersFanatics</title><body style="font-family:system-ui,sans-serif;max-width:560px;margin:15vh auto;padding:0 20px;line-height:1.5">'
        . '<h1>Slow down a little</h1><p>You opened a lot of rider and equipment pages in a short time. Please wait a few minutes and try again.</p>'
        . '<p><a href="/">Back to RidersFanatics</a></p></body></html>';
    exit;
}

/**
 * Contrôle une requête vers une ressource protégée. Ne renvoie rien si elle passe ; sinon répond 429 / 403 et s'arrête.
 * @param string $kind 'page', 'fragment' ou 'data' (voir rf_guard_weight)
 */
function rf_guard(string $kind = 'page'): void
{
    $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    $ua = (string) ($_SERVER['HTTP_USER_AGENT'] ?? '');
    if ($ip === '' || rf_guard_verified_crawler($ip, $ua)) {
        return;
    }
    $now = time();
    $weight = rf_guard_weight($kind);
    $retry = 0;
    $banned = false;
    rf_guard_cleanup();
    rf_guard_update(rf_guard_ip_key($ip), static function (array $s) use ($now, $weight, &$retry, &$banned): array {
        if (($s['ban'] ?? 0) > $now) {
            $banned = true;
            $retry = $s['ban'] - $now;
            return $s;
        }
        unset($s['ban']);
        foreach (RF_GUARD_LIMITS as $w => [$len, $max]) {
            $start = intdiv($now, $len) * $len;
            if (($s[$w][0] ?? 0) !== $start) {
                $s[$w] = [$start, 0.0];
            }
            if ($s[$w][1] + $weight > $max) {
                $retry = max($retry, $start + $len - $now);
            }
        }
        if ($retry === 0) {
            foreach (array_keys(RF_GUARD_LIMITS) as $w) {
                $s[$w][1] = round($s[$w][1] + $weight, 2);
            }
        }
        return $s;
    });
    if ($banned) {
        rf_guard_deny(403, $retry);
    }
    if ($retry > 0) {
        rf_guard_deny(429, $retry);
    }
}

/** Lien piège ouvert : bannit l'IP (sauf moteur vérifié, par prudence). */
function rf_guard_trap(): void
{
    $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    if ($ip === '' || rf_guard_verified_crawler($ip, (string) ($_SERVER['HTTP_USER_AGENT'] ?? ''))) {
        return;
    }
    $until = time() + RF_GUARD_BAN_SECONDS;
    rf_guard_update(rf_guard_ip_key($ip), static fn (array $s): array => ['ban' => $until] + $s);
}
