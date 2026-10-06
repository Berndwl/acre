/**
 * Paired Reset Certification Test
 * Runs seed101_oracle_reset_test and seed101_acre_reset_test.
 * Verifies identical spawn XYZ, identical inventory, identical block configuration,
 * identical server mechanics, and identical SCENARIO_STATE_HASH.
 */

const { ArenaManager } = require('./arena_manager');
const mineflayer = require('mineflayer');

async function runResetForAgent(agentName, seed) {
  return new Promise((resolve, reject) => {
    const bot = mineflayer.createBot({
      host: '127.0.0.1',
      port: 25565,
      username: `ACRE_Rst_${agentName.slice(0, 4)}`,
      version: '26.1',
      auth: 'offline'
    });

    bot.once('spawn', async () => {
      try {
        const mgr = new ArenaManager(bot);
        const state = await mgr.resetArena(seed);
        bot.quit();
        resolve(state);
      } catch (err) {
        bot.quit();
        reject(err);
      }
    });

    bot.on('error', (e) => reject(e));
  });
}

async function main() {
  console.log('======================================================');
  console.log('ACRE-MF PAIRED RESET CERTIFICATION');
  console.log('Seed: 101 | Agents: Oracle vs Adaptive ACRE');
  console.log('======================================================');

  console.log('\n[TEST 1] Running seed101_oracle_reset_test...');
  const oracleState = await runResetForAgent('Oracle', 101);
  console.log('Oracle Spawn:', oracleState.spawn);
  console.log('Oracle Inventory:', oracleState.inventory);
  console.log('Oracle Hash:', oracleState.scenario_state_hash);

  await new Promise(r => setTimeout(r, 1000));

  console.log('\n[TEST 2] Running seed101_acre_reset_test...');
  const acreState = await runResetForAgent('Adaptive ACRE', 101);
  console.log('ACRE Spawn:', acreState.spawn);
  console.log('ACRE Inventory:', acreState.inventory);
  console.log('ACRE Hash:', acreState.scenario_state_hash);

  // Assertion checks
  const checks = [
    { name: 'Spawn X match', pass: oracleState.spawn.x === acreState.spawn.x },
    { name: 'Spawn Y match', pass: oracleState.spawn.y === acreState.spawn.y },
    { name: 'Spawn Z match', pass: oracleState.spawn.z === acreState.spawn.z },
    { name: 'Inventory match', pass: JSON.stringify(oracleState.inventory) === JSON.stringify(acreState.inventory) },
    { name: 'Blocks match', pass: JSON.stringify(oracleState.blocks) === JSON.stringify(acreState.blocks) },
    { name: 'Server mechanics match', pass: JSON.stringify(oracleState.server_mechanics) === JSON.stringify(acreState.server_mechanics) },
    { name: 'Scenario State Hash match', pass: oracleState.scenario_state_hash === acreState.scenario_state_hash }
  ];

  console.log('\n--- VERIFICATION CHECKS ---');
  let allPass = true;
  for (const c of checks) {
    console.log(`- ${c.name}: ${c.pass ? 'PASS' : 'FAIL'}`);
    if (!c.pass) allPass = false;
  }

  console.log('------------------------------------------------------');
  if (allPass) {
    console.log('VERDICT:\nPAIRED RESET:\nCERTIFIED');
    process.exit(0);
  } else {
    console.log('VERDICT:\nPAIRED RESET:\nFAILED');
    process.exit(1);
  }
}

main().catch(err => {
  console.error('Fatal error during reset certification:', err);
  process.exit(1);
});
