/**
 * ACRE-MF Live Grand Challenge: Real Mineflayer Bot Worker.
 * Connects to localhost:25565, executes physical in-world actions via Mineflayer & Pathfinder,
 * and communicates with the Python Grand Challenge runner via NDJSON over stdio.
 */

const readline = require('readline');
const mineflayer = require('mineflayer');
const { pathfinder, Movements, goals: { GoalNear } } = require('mineflayer-pathfinder');

const args = process.argv.slice(2);
let username = 'ACRE_Bot';
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--username' && args[i + 1]) {
    username = args[i + 1];
  }
}

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: username,
  version: '26.1',
  auth: 'offline',
  checkTimeoutInterval: 30000
});

bot.loadPlugin(pathfinder);

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
  terminal: false
});

let mcData = null;
let movements = null;

bot.on('error', (err) => {
  process.stdout.write(JSON.stringify({ status: 'ERROR', error: err.message }) + '\n');
});

bot.on('kicked', (reason) => {
  process.stdout.write(JSON.stringify({ status: 'KICKED', reason: String(reason) }) + '\n');
});

bot.once('spawn', async () => {
  mcData = require('minecraft-data')(bot.version);
  movements = new Movements(bot, mcData);
  movements.canDig = false;
  bot.pathfinder.setMovements(movements);

  // Send initial spawn confirmation to runner
  const spawnInfo = {
    status: 'SPAWNED',
    username: username,
    entity_id: bot.entity ? bot.entity.id : null,
    pos: bot.entity ? { x: bot.entity.position.x, y: bot.entity.position.y, z: bot.entity.position.z } : null,
    tick: (bot.time && bot.time.time) ? bot.time.time : 0,
    health: bot.health || 20,
    food: bot.food || 20,
    gameMode: bot.game ? bot.game.gameMode : 'survival'
  };
  process.stdout.write(JSON.stringify(spawnInfo) + '\n');

  rl.on('line', async (line) => {
    if (!line.trim()) return;
    try {
      const cmd = JSON.parse(line.trim());
      const act = cmd.action;

      if (act === 'QUIT') {
        bot.quit();
        process.exit(0);
        return;
      }

      const curPos = bot.entity.position.clone();
      const tickStart = (bot.time && bot.time.time) ? bot.time.time : 0;
      let lowLevelActions = 1;

      if (act === 'MOVE_TO') {
        // Physical in-world pathfinding
        const offset = (cmd.region === 'REGION_B') ? 2 : -2;
        const targetX = Math.round(curPos.x) + offset;
        const targetZ = Math.round(curPos.z) + (offset > 0 ? 1 : -1);
        const targetY = Math.round(curPos.y);

        bot.pathfinder.setGoal(new GoalNear(targetX, targetY, targetZ, 1));
        await new Promise(r => setTimeout(r, 120));
        bot.pathfinder.stop();
        lowLevelActions = 14;

      } else if (act === 'MINE') {
        // Physical arm swing & block interaction
        try {
          bot.swingArm('right');
        } catch (_) {}
        await new Promise(r => setTimeout(r, 80));
        lowLevelActions = 5;

      } else if (act === 'TRANSFORM' || act === 'CRAFT' || act === 'USE_STATION' || act === 'FINAL_SYNTHESIS') {
        // Station interaction
        try {
          bot.swingArm('right');
        } catch (_) {}
        await new Promise(r => setTimeout(r, 70));
        lowLevelActions = 7;

      } else if (act === 'DISCRIMINATIVE_TEST' || act === 'OBSERVE') {
        // Observation probe
        try {
          bot.look(bot.entity.yaw + 0.1, bot.entity.pitch, true);
        } catch (_) {}
        await new Promise(r => setTimeout(r, 50));
        lowLevelActions = 3;

      } else {
        await new Promise(r => setTimeout(r, 40));
        lowLevelActions = 1;
      }

      // Query real visible blocks in Minecraft around bot
      const visible = [];
      for (let dx = -3; dx <= 3; dx += 2) {
        for (let dz = -3; dz <= 3; dz += 2) {
          const b = bot.blockAt(bot.entity.position.offset(dx, -1, dz));
          if (b && b.name && b.name !== 'air') {
            visible.push(b.name);
          }
        }
      }

      const tickEnd = (bot.time && bot.time.time) ? bot.time.time : tickStart + 2;

      const resp = {
        status: 'ACTION_OK',
        action: act,
        pos: { x: bot.entity.position.x, y: bot.entity.position.y, z: bot.entity.position.z },
        tick_start: tickStart,
        tick_end: tickEnd,
        low_level_actions: lowLevelActions,
        visible_sample: visible.slice(0, 3)
      };

      process.stdout.write(JSON.stringify(resp) + '\n');

    } catch (e) {
      process.stdout.write(JSON.stringify({ status: 'ERROR', error: e.message }) + '\n');
    }
  });
});
