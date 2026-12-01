<?php
require_once dirname(__DIR__) . "/config.php";

$pdo = new PDO(
    "mysql:host=$host;dbname=$dbname;charset=utf8mb4",
    $username,
    $password,
    [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
    ]
);

function h($value): string
{
    return htmlspecialchars((string)$value, ENT_QUOTES, 'UTF-8');
}

// Get registered nodes for the dropdown.
$registeredQuery = $pdo->query(
    "SELECT node_name, manufacturer, longitude, latitude
     FROM sensor_register
     ORDER BY node_name ASC"
);
$registeredNodes = $registeredQuery->fetchAll();

if (count($registeredNodes) === 0) {
    die('No registered sensors were found.');
}

$requestedNode = $_GET['node'] ?? $registeredNodes[0]['node_name'];
$registeredNames = array_column($registeredNodes, 'node_name');

// Only allow a node that actually exists in sensor_register.
$selectedNode = in_array($requestedNode, $registeredNames, true)
    ? $requestedNode
    : $registeredNodes[0]['node_name'];

// Retrieve measurements for the selected node.
$dataQuery = $pdo->prepare(
    "SELECT node_name, time_received, temperature, light_level
     FROM sensor_data
     WHERE node_name = :node_name
     ORDER BY time_received ASC"
);
$dataQuery->execute(['node_name' => $selectedNode]);
$sensorData = $dataQuery->fetchAll();

// Calculate statistics for the selected node.
$statsQuery = $pdo->prepare(
    "SELECT
         COUNT(*) AS measurement_count,
         AVG(temperature) AS average_temperature,
         MIN(temperature) AS minimum_temperature,
         MAX(temperature) AS maximum_temperature,
         AVG(light_level) AS average_light_level,
         MIN(light_level) AS minimum_light_level,
         MAX(light_level) AS maximum_light_level
     FROM sensor_data
     WHERE node_name = :node_name"
);
$statsQuery->execute(['node_name' => $selectedNode]);
$stats = $statsQuery->fetch();

// Retrieve counters for every registered node.
$activityQuery = $pdo->query(
    "SELECT r.node_name,
            COALESCE(a.message_count, 0) AS message_count
     FROM sensor_register r
     LEFT JOIN sensor_activity a ON a.node_name = r.node_name
     ORDER BY r.node_name ASC"
);
$activity = $activityQuery->fetchAll();

$chartLabels = array_column($sensorData, 'time_received');
$chartTemperature = array_map(
    static fn($row) => $row['temperature'] === null ? null : (float)$row['temperature'],
    $sensorData
);
$chartLight = array_map(
    static fn($row) => $row['light_level'] === null ? null : (float)$row['light_level'],
    $sensorData
);
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="refresh" content="15">
    <title>IoT Sensor Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --blue: #245b7a;
            --dark-blue: #183b56;
            --background: #eef3f7;
            --card: #ffffff;
            --border: #d4dee7;
        }

        * { box-sizing: border-box; }

        body {
            font-family: Arial, sans-serif;
            background: var(--background);
            color: #1f2933;
            max-width: 1100px;
            margin: 0 auto;
            padding: 24px;
        }

        h1 { color: var(--dark-blue); margin-top: 0; }
        h2 { color: var(--blue); margin-top: 0; }

        .card {
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 22px;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.05);
        }

        .controls {
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
        }

        select, button {
            font-size: 1rem;
            padding: 9px 12px;
            border: 1px solid #9fb3c2;
            border-radius: 6px;
        }

        button {
            background: var(--blue);
            color: white;
            cursor: pointer;
        }

        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 12px;
        }

        .stat {
            background: #f5f9fc;
            border-left: 4px solid var(--blue);
            padding: 12px;
            border-radius: 5px;
        }

        .stat-label {
            display: block;
            color: #52606d;
            font-size: 0.9rem;
        }

        .stat-value {
            display: block;
            color: var(--dark-blue);
            font-size: 1.35rem;
            font-weight: bold;
            margin-top: 4px;
        }

        .table-wrapper { overflow-x: auto; }

        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
        }

        th {
            background: var(--blue);
            color: white;
            padding: 11px;
            text-align: left;
        }

        td {
            border: 1px solid var(--border);
            padding: 9px;
        }

        tr:nth-child(even) { background: #f5f9fc; }
        .chart-container { position: relative; height: 380px; }
        .empty { color: #52606d; font-style: italic; }
    </style>
</head>
<body>
    <h1>IoT Sensor Dashboard</h1>

    <section class="card">
        <h2>Select a Node</h2>
        <form method="get" class="controls">
            <label for="node">Registered node:</label>
            <select id="node" name="node">
                <?php foreach ($registeredNodes as $node): ?>
                    <option value="<?= h($node['node_name']) ?>"
                        <?= $node['node_name'] === $selectedNode ? 'selected' : '' ?>>
                        <?= h($node['node_name']) ?>
                    </option>
                <?php endforeach; ?>
            </select>
            <button type="submit">Update</button>
        </form>
        <p>Page refreshes automatically every 15 seconds.</p>
    </section>

    <section class="card">
        <h2>Statistics for <?= h($selectedNode) ?></h2>
        <div class="stats">
            <div class="stat">
                <span class="stat-label">Valid measurements</span>
                <span class="stat-value"><?= h($stats['measurement_count']) ?></span>
            </div>
            <div class="stat">
                <span class="stat-label">Average temperature</span>
                <span class="stat-value">
                    <?= $stats['average_temperature'] !== null
                        ? number_format((float)$stats['average_temperature'], 2) . ' °C'
                        : 'No data' ?>
                </span>
            </div>
            <div class="stat">
                <span class="stat-label">Minimum temperature</span>
                <span class="stat-value">
                    <?= $stats['minimum_temperature'] !== null
                        ? number_format((float)$stats['minimum_temperature'], 2) . ' °C'
                        : 'No data' ?>
                </span>
            </div>
            <div class="stat">
                <span class="stat-label">Maximum temperature</span>
                <span class="stat-value">
                    <?= $stats['maximum_temperature'] !== null
                        ? number_format((float)$stats['maximum_temperature'], 2) . ' °C'
                        : 'No data' ?>
                </span>
            </div>
            <div class="stat">
                <span class="stat-label">Average light level</span>
                <span class="stat-value">
                    <?= $stats['average_light_level'] !== null
                        ? number_format((float)$stats['average_light_level'], 2)
                        : 'No data' ?>
                </span>
            </div>
            <div class="stat">
                <span class="stat-label">Minimum light level</span>
                <span class="stat-value">
                    <?= $stats['minimum_light_level'] !== null
                        ? number_format((float)$stats['minimum_light_level'], 0)
                        : 'No data' ?>
                </span>
            </div>
            <div class="stat">
                <span class="stat-label">Maximum light level</span>
                <span class="stat-value">
                    <?= $stats['maximum_light_level'] !== null
                        ? number_format((float)$stats['maximum_light_level'], 0)
                        : 'No data' ?>
                </span>
            </div>
        </div>
    </section>

    <section class="card">
        <h2>Measurements for <?= h($selectedNode) ?></h2>
        <?php if (count($sensorData) === 0): ?>
            <p class="empty">No measurements have been received for this node.</p>
        <?php else: ?>
            <div class="chart-container">
                <canvas id="sensorChart"></canvas>
            </div>
        <?php endif; ?>
    </section>

    <section class="card">
        <h2>Node Activity Counts</h2>
        <div class="table-wrapper">
            <table>
                <tr>
                    <th>Node</th>
                    <th>Valid unique measurements</th>
                </tr>
                <?php foreach ($activity as $row): ?>
                    <tr>
                        <td><?= h($row['node_name']) ?></td>
                        <td><?= h($row['message_count']) ?></td>
                    </tr>
                <?php endforeach; ?>
            </table>
        </div>
    </section>

    <section class="card">
        <h2>Measurement Records</h2>
        <div class="table-wrapper">
            <table>
                <tr>
                    <th>Node</th>
                    <th>Time received</th>
                    <th>Temperature (°C)</th>
                    <th>Light level</th>
                </tr>
                <?php foreach ($sensorData as $row): ?>
                    <tr>
                        <td><?= h($row['node_name']) ?></td>
                        <td><?= h($row['time_received']) ?></td>
                        <td><?= h($row['temperature']) ?></td>
                        <td><?= h($row['light_level']) ?></td>
                    </tr>
                <?php endforeach; ?>
            </table>
        </div>
    </section>

    <?php if (count($sensorData) > 0): ?>
    <script>
        const chartLabels = <?= json_encode($chartLabels) ?>;
        const temperatureData = <?= json_encode($chartTemperature) ?>;
        const lightData = <?= json_encode($chartLight) ?>;

        new Chart(document.getElementById('sensorChart'), {
            type: 'line',
            data: {
                labels: chartLabels,
                datasets: [
                    {
                        label: 'Temperature (°C)',
                        data: temperatureData,
                        borderColor: '#d64545',
                        backgroundColor: 'rgba(214, 69, 69, 0.15)',
                        tension: 0.2,
                        yAxisID: 'temperatureAxis'
                    },
                    {
                        label: 'Light level',
                        data: lightData,
                        borderColor: '#e0a400',
                        backgroundColor: 'rgba(224, 164, 0, 0.15)',
                        stepped: true,
                        yAxisID: 'lightAxis'
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        title: { display: true, text: 'Measurement time' }
                    },
                    temperatureAxis: {
                        type: 'linear',
                        position: 'left',
                        title: { display: true, text: 'Temperature (°C)' }
                    },
                    lightAxis: {
                        type: 'linear',
                        position: 'right',
                        min: 0,
                        max: 1,
                        ticks: { stepSize: 1 },
                        grid: { drawOnChartArea: false },
                        title: { display: true, text: 'Light level (0/1)' }
                    }
                }
            }
        });
    </script>
    <?php endif; ?>
</body>
</html>
