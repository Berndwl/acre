const { spawn } = require('child_process');

const proc = spawn('node', ['forensic_worker.js', '--username', 'TestBot1', '--seed', '101'], {
  stdio: ['pipe', 'pipe', 'inherit']
});

proc.stdout.on('data', (d) => {
  const line = d.toString();
  console.log('WORKER_OUT:', line.trim());
  if (line.includes('READY')) {
    console.log('Sending MINE block_01...');
    proc.stdin.write(JSON.stringify({ action: 'MINE', target: 'block_01', params: {} }) + '\n');
  } else if (line.includes('STEP_OK')) {
    console.log('Step finished! Quitting...');
    proc.stdin.write(JSON.stringify({ action: 'QUIT' }) + '\n');
  }
});
