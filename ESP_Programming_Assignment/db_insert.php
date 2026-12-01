<?php
require_once dirname(__DIR__) . "/config.php";

header('Content-Type: text/plain; charset=utf-8');

$pdo = null;

try {
    $pdo = new PDO(
        "mysql:host=$host;dbname=$dbname;charset=utf8mb4",
        $username,
        $password,
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
        ]
    );

    // Accept normal GET requests or Base64-encoded query strings.
    if (isset($_GET['nodeId']) || isset($_GET['node_name'])) {
        $parameters = $_GET;
    } else {
        $encodedMessage = $_SERVER['QUERY_STRING'] ?? '';
        $decodedMessage = base64_decode($encodedMessage, true);

        if ($decodedMessage === false || $decodedMessage === '') {
            http_response_code(400);
            exit("Error: invalid Base64 message.\n");
        }

        parse_str($decodedMessage, $parameters);
    }

    $nodeName = $parameters['nodeId']
        ?? $parameters['node_name']
        ?? null;

    $timeReceived = $parameters['timeReceived']
        ?? $parameters['time_received']
        ?? $parameters['time']
        ?? null;

    $temperature = $parameters['nodeTemp']
        ?? $parameters['temperature']
        ?? null;

    $lightLevel = $parameters['lightLevel']
        ?? $parameters['light_level']
        ?? null;

    // All four values are required.
    if (
        $nodeName === null ||
        $timeReceived === null ||
        $temperature === null ||
        $lightLevel === null ||
        trim((string)$timeReceived) === ''
    ) {
        http_response_code(400);
        exit("Error: node, timestamp, temperature, and light level are required.\n");
    }

    $nodeName = trim((string)$nodeName);
    $timeReceived = trim((string)$timeReceived);

    // Match the registered database names exactly.
    if (!preg_match('/^Node_[12]$/', $nodeName)) {
        http_response_code(400);
        exit("Error: node must be Node_1 or Node_2.\n");
    }

    if (!is_numeric($temperature)) {
        http_response_code(400);
        exit("Error: invalid temperature.\n");
    }

    // HW-486 digital output should be 0 or 1.
    if (!is_numeric($lightLevel) || $lightLevel < 0 || $lightLevel > 1) {
        http_response_code(400);
        exit("Error: light level must be 0 or 1.\n");
    }

    // Require YYYY-MM-DD HH:MM:SS.
    $date = DateTime::createFromFormat(
        '!Y-m-d H:i:s',
        $timeReceived
    );

    $dateErrors = DateTime::getLastErrors();

    if (
        !$date ||
        ($dateErrors !== false &&
        (
            $dateErrors['warning_count'] > 0 ||
            $dateErrors['error_count'] > 0
        )) ||
        $date->format('Y-m-d H:i:s') !== $timeReceived
    ) {
        http_response_code(400);
        exit("Error: timestamp must use YYYY-MM-DD HH:MM:SS format.\n");
    }

    // Confirm that the node is registered.
    $registered = $pdo->prepare(
        "SELECT COUNT(*)
         FROM sensor_register
         WHERE node_name = :node_name"
    );

    $registered->execute([
        'node_name' => $nodeName
    ]);

    if ((int)$registered->fetchColumn() === 0) {
        http_response_code(400);
        exit("Error: node is not registered.\n");
    }

    // Treat duplicate retransmissions as successfully delivered.
    $duplicate = $pdo->prepare(
        "SELECT COUNT(*)
         FROM sensor_data
         WHERE node_name = :node_name
         AND time_received = :time_received"
    );

    $duplicate->execute([
        'node_name' => $nodeName,
        'time_received' => $timeReceived
    ]);

    if ((int)$duplicate->fetchColumn() > 0) {
        echo "Already stored successfully.\n";
        echo "Node: $nodeName\n";
        echo "Timestamp: $timeReceived\n";
        exit;
    }

    $pdo->beginTransaction();

    // Store the new measurement.
    $insert = $pdo->prepare(
        "INSERT INTO sensor_data
        (node_name, time_received, temperature, light_level)
        VALUES
        (:node_name, :time_received, :temperature, :light_level)"
    );

    $insert->execute([
        'node_name' => $nodeName,
        'time_received' => $timeReceived,
        'temperature' => $temperature,
        'light_level' => $lightLevel
    ]);

    // Increase the counter only after successful storage.
    $activity = $pdo->prepare(
        "INSERT INTO sensor_activity
        (node_name, message_count)
        VALUES
        (:node_name, 1)
        ON DUPLICATE KEY UPDATE
        message_count = message_count + 1"
    );

    $activity->execute([
        'node_name' => $nodeName
    ]);

    $pdo->commit();

    echo "Data inserted successfully.\n";
    echo "Node: $nodeName\n";
    echo "Timestamp: $timeReceived\n";
    echo "Temperature: $temperature\n";
    echo "Light level: $lightLevel\n";

} catch (PDOException $e) {
    if ($pdo !== null && $pdo->inTransaction()) {
        $pdo->rollBack();
    }

    http_response_code(500);
    echo "Database error: " . $e->getMessage() . "\n";
}
?>