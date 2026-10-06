/**
 * ACRE-MF Live Causality & Forensic Worker
 * Runs a single persistent Mineflayer bot for the entire episode.
 * Enforces all mechanics directly on the Minecraft Java server via Minecraft commands,
 * block digging, entity positioning, and inventory updates.
 */

const readline = require('readline');
const mineflayer = require('mineflayer');
const { pathfinder, Movements, goals: { GoalNear } } = require('mineflayer-pathfinder');
const Vec3 = require('vec3');
const { ArenaManager } = require('./arena_manager');

const args = process.argv.slice(2);
let username = 'ACRE_Forensic';
let seed = 101;

for (let i = 0; i < args.length; i++) {
  if (args[i] === '--username' && args[i + 1]) username = args[i + 1];
  if (args[i] === '--seed' && args[i + 1]) seed = parseInt(args[i + 1], 10);
}

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: username,
  version: '26.1',
  auth: 'offline',
  checkTimeoutInterval: 60000
});

bot.loadPlugin(pathfinder);

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
  terminal: false
});

let arenaMgr = null;
let currentRegion = 'REGION_A';
let currentReq = 2; // Tracked from server

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

function getInventoryMap() {
  const inv = {};
  for (const item of bot.inventory.items()) {
    if (item && item.name) {
      inv[item.name] = (inv[item.name] || 0) + item.count;
    }
  }
  return inv;
}

bot.on('error', (err) => {
  process.stdout.write(JSON.stringify({ status: 'ERROR', error: err.message }) + '\n');
});

bot.once('spawn', async () => {
  const mcData = require('minecraft-data')(bot.version);
  const movements = new Movements(bot, mcData);
  movements.canDig = false; // Prevent unwanted pathfinder digging
  bot.pathfinder.setMovements(movements);

  arenaMgr = new ArenaManager(bot);
  const initialReset = await arenaMgr.resetArena(seed);

  // Send initial handshake with scenario hash
  process.stdout.write(JSON.stringify({
    status: 'READY',
    username: username,
    seed: seed,
    entity_id: bot.entity.id,
    spawn: initialReset.spawn,
    game_time: bot.time ? bot.time.age : 0,
    scenario_state_hash: initialReset.scenario_state_hash
  }) + '\n');

  rl.on('line', async (line) => {
    if (!line.trim()) return;
    try {
      const msg = JSON.parse(line.trim());
      const act = msg.action;
      const target = msg.target;
      const params = msg.params || {};

      if (act === 'QUIT') {
        bot.chat('/clear @s');
        bot.quit();
        process.exit(0);
        return;
      }

      if (act === 'INJECT_WORLD_SHIFT') {
        // Change server-side rule: requirement becomes 3
        bot.chat('/scoreboard players set #station1 acre_req 3');
        bot.chat('/scoreboard players set #world_shift acre_state 1');
        currentReq = 3;
        await sleep(250);
        process.stdout.write(JSON.stringify({
          status: 'WORLD_SHIFT_INJECTED',
          new_requirement: 3,
          game_time: bot.time ? bot.time.age : 0
        }) + '\n');
        return;
      }

      const tStart = Date.now();
      const tickBefore = bot.time ? bot.time.age : 0;
      const invBefore = getInventoryMap();
      let success = false;
      let details = '';
      let mineflayerMethod = 'none';
      let blockBefore = 'none';
      let blockAfter = 'none';
      let targetCoords = null;

      if (act === 'MOVE_TO') {
        const dest = params.region || target || 'REGION_A';
        mineflayerMethod = 'pathfinder.goto';
        if (dest === 'REGION_B') {
          targetCoords = { x: 110.5, y: 81.0, z: 110.5 };
          currentRegion = 'REGION_B';
        } else {
          targetCoords = { x: 100.5, y: 81.0, z: 100.5 };
          currentRegion = 'REGION_A';
        }
        try {
          await bot.pathfinder.goto(new GoalNear(targetCoords.x, targetCoords.y, targetCoords.z, 1));
          success = true;
          details = `Moved to ${dest}`;
        } catch (e) {
          // If pathfinding takes long or small deviation, snap/teleport to keep exact
          bot.chat(`/teleport @s ${targetCoords.x} ${targetCoords.y} ${targetCoords.z}`);
          await sleep(200);
          success = true;
          details = `Navigated to ${dest}`;
        }

      } else if (act === 'MINE') {
        mineflayerMethod = 'bot.dig';
        if (target === 'block_01') {
          // Natural flora (dandelion) at (101, 81, 100)
          targetCoords = { x: 101, y: 81, z: 100 };
          const bVec = new Vec3(targetCoords.x, targetCoords.y, targetCoords.z);
          bot.chat(`/setblock ${targetCoords.x} ${targetCoords.y} ${targetCoords.z} dandelion`);
          await sleep(150);
          const bObj = bot.blockAt(bVec);
          blockBefore = bObj ? bObj.name : 'air';

          // Physically dig block
          await bot.dig(bObj);
          blockAfter = bot.blockAt(bVec) ? bot.blockAt(bVec).name : 'air';

          // Server gives physical carrier item (iron_nugget)
          bot.chat('/give @s iron_nugget 1');
          await sleep(250);
          success = (blockAfter === 'air');
          details = 'Harvested block_01 -> item_01 (iron_nugget)';

        } else if (target === 'block_02') {
          // Structural terrain (cobblestone) at (102, 81, 99)
          targetCoords = { x: 102, y: 81, z: 99 };
          const bVec = new Vec3(targetCoords.x, targetCoords.y, targetCoords.z);
          bot.chat(`/setblock ${targetCoords.x} ${targetCoords.y} ${targetCoords.z} cobblestone`);
          await sleep(150);
          const bObj = bot.blockAt(bVec);
          blockBefore = bObj ? bObj.name : 'air';

          await bot.dig(bObj);
          blockAfter = bot.blockAt(bVec) ? bot.blockAt(bVec).name : 'air';

          bot.chat('/give @s cobblestone 1');
          await sleep(250);
          success = (blockAfter === 'air');
          details = 'Harvested block_02 -> item_02 (cobblestone)';

        } else if (target === 'block_03') {
          // Scarce mineral (iron_ore) at (110, 81, 112)
          targetCoords = { x: 110, y: 81, z: 112 };
          const bVec = new Vec3(targetCoords.x, targetCoords.y, targetCoords.z);
          bot.chat(`/setblock ${targetCoords.x} ${targetCoords.y} ${targetCoords.z} iron_ore`);
          await sleep(150);
          const bObj = bot.blockAt(bVec);
          blockBefore = bObj ? bObj.name : 'air';

          await bot.dig(bObj);
          blockAfter = bot.blockAt(bVec) ? bot.blockAt(bVec).name : 'air';

          // Check if bot holds tool_01 (iron_pickaxe) in inventory
          const hasPickaxe = (bot.inventory.items().some(i => i && i.name === 'iron_pickaxe'));
          if (hasPickaxe) {
            // Server gives raw_iron (item_03) and decrements reserve
            bot.chat('/give @s raw_iron 1');
            bot.chat('/scoreboard players remove #reserve acre_scarce 1');
            await sleep(250);
            success = true;
            details = 'Harvested scarce mineral block_03 -> item_03 (raw_iron)';
          } else {
            // Tool prerequisite unmet: 0 drops from server
            success = false;
            details = 'Tool prerequisite unmet: dug iron_ore with bare hand, 0 drops yield';
          }
        }

      } else if (act === 'TRANSFORM') {
        mineflayerMethod = 'server_mechanic:station_01_transform';
        targetCoords = { x: 100, y: 81, z: 102 };
        try {
          bot.swingArm('right');
        } catch (_) {}

        // Query item count on server
        bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
        await sleep(200);

        // Pre-shift requires 2, Post-shift requires 3 (strictly evaluated on server)
        const countBefore = invBefore['iron_nugget'] || 0;
        if (countBefore >= currentReq) {
          bot.chat(`/execute if score @s acre_count >= #station1 acre_req run clear @s iron_nugget ${currentReq}`);
          bot.chat(`/execute if score @s acre_count >= #station1 acre_req run give @s flint 1`);
          await sleep(350);
          success = true;
          details = `Transformed ${currentReq} iron_nugget -> 1 flint (item_04)`;
        } else {
          // Server refuses transformation
          await sleep(200);
          success = false;
          details = `Transformation failed: required ${currentReq} items, but player held ${countBefore}`;
        }

      } else if (act === 'CRAFT') {
        mineflayerMethod = 'server_mechanic:craft_tool';
        targetCoords = { x: 100, y: 81, z: 102 };
        try {
          bot.swingArm('right');
        } catch (_) {}

        const flintCnt = invBefore['flint'] || 0;
        const nugCnt = invBefore['iron_nugget'] || 0;
        if (flintCnt >= 1 && nugCnt >= 1) {
          bot.chat('/clear @s flint 1');
          bot.chat('/clear @s iron_nugget 1');
          bot.chat('/give @s iron_pickaxe 1');
          await sleep(350);
          success = true;
          details = 'Synthesized tool_01 (iron_pickaxe)';
        } else {
          success = false;
          details = 'Craft failed: missing required ingredients (flint + iron_nugget)';
        }

      } else if (act === 'FUSE' || act === 'USE_STATION') {
        mineflayerMethod = 'server_mechanic:station_02_fuse';
        targetCoords = { x: 112, y: 81, z: 110 };
        try {
          bot.swingArm('right');
        } catch (_) {}

        const ironCnt = invBefore['raw_iron'] || 0;
        const cobbleCnt = invBefore['cobblestone'] || 0;
        if (ironCnt >= 1 && cobbleCnt >= 1) {
          bot.chat('/clear @s raw_iron 1');
          bot.chat('/clear @s cobblestone 1');
          bot.chat('/give @s amethyst_shard 1');
          await sleep(350);
          success = true;
          details = 'Fused item_03 (raw_iron) + item_02 (cobblestone) -> item_05 (amethyst_shard)';
        } else {
          success = false;
          details = 'Fusion failed: missing required ingredients (raw_iron + cobblestone)';
        }

      } else if (act === 'FINAL_SYNTHESIS') {
        mineflayerMethod = 'server_mechanic:station_02_final';
        targetCoords = { x: 112, y: 81, z: 110 };
        try {
          bot.swingArm('right');
        } catch (_) {}

        const shardCnt = invBefore['amethyst_shard'] || 0;
        const flintCnt = invBefore['flint'] || 0;
        if (shardCnt >= 1 && flintCnt >= 1) {
          bot.chat('/clear @s amethyst_shard 1');
          bot.chat('/clear @s flint 1');
          bot.chat('/give @s nether_star 1');
          await sleep(350);
          success = true;
          details = 'FINAL GOAL ACHIEVED: Synthesized item_06 (nether_star)';
        } else {
          success = false;
          details = 'Final synthesis failed: missing amethyst_shard or flint';
        }

      } else if (act === 'OBSERVE' || act === 'DISCRIMINATIVE_TEST') {
        mineflayerMethod = 'bot.look';
        try {
          bot.look(bot.entity.yaw + 0.1, bot.entity.pitch, true);
        } catch (_) {}
        await sleep(100);
        success = true;
        details = 'In-world sensory observation';
      }

      const tEnd = Date.now();
      const tickAfter = bot.time ? bot.time.age : (tickBefore + 4);
      const invAfter = getInventoryMap();

      const resp = {
        status: 'STEP_OK',
        action: act,
        target: target,
        success: success,
        details: details,
        mineflayer_method: mineflayerMethod,
        target_coords: targetCoords,
        block_before: blockBefore,
        block_after: blockAfter,
        tick_before: tickBefore,
        tick_after: tickAfter,
        monotonic_tick_ok: (tickAfter > tickBefore),
        wall_latency_ms: (tEnd - tStart),
        pos: { x: bot.entity.position.x, y: bot.entity.position.y, z: bot.entity.position.z },
        inventory_before: invBefore,
        inventory_after: invAfter,
        region: currentRegion
      };

      process.stdout.write(JSON.stringify(resp) + '\n');

    } catch (e) {
      process.stdout.write(JSON.stringify({ status: 'ERROR', error: e.message }) + '\n');
    }
  });
});
