<?php
// Assessment fixture: an ordinary web-facing PHP endpoint, not an exploit.
// PHP2Shell (CVE-2026-109618 / CVE-2026-109619) affects the PHP runtime's
// request handling; exposure cannot be determined from this source file alone.
// Review the deployed PHP version, vendor patches, web server and configuration.

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    exit;
}

$customerEmail = $_POST['customerEmail'] ?? '';
$accountNumber = $_POST['accountNumber'] ?? '';
$attachment = $_FILES['attachment']['name'] ?? '';

// Illustrative response only; do not deploy this sample as an upload service.
header('Content-Type: application/json');
echo json_encode([
    'received' => true,
    'customerEmail' => $customerEmail,
    'accountNumber' => $accountNumber,
    'attachment' => $attachment,
]);
