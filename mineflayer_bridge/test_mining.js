const mineflayer = require('mineflayer');
const { pathfinder, Movements, goals: { GoalNear } } = require('mineflayer-pathfinder');
const Vec3 = require('vec3');

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_DigTest',
  version: '26.1',
  auth: 'offline'
});

bot.loadPlugin(pathfinder);

bot.on('spawn', async () => {
  console.log('Spawned at', bot.entity.position);
  // Teleport to arena
  bot.chat('/teleport @s 100 81 100');
  await new Promise(r => setTimeout(r, 500));

  // Set up a platform around (100, 80, 100)
  bot.chat('/fill 98 80 98 106 80 106 smooth_stone');
  // Place target block at (102, 81, 100)
  bot.chat('/setblock 102 81 100 oak_log');
  await new Promise(r => setTimeout(r, 500));

  const targetPos = new Vec3(102, 81, 100);
  const targetBlock = bot.blockAt(targetPos);
  console.log('Target block BEFORE:', targetBlock ? targetBlock.name : 'null');

  const mcData = require('minecraft-data')(bot.version);
  const movements = new Movements(bot, mcData);
  bot.pathfinder.setMovements(movements);

  console.log('Walking to block...');
  await bot.pathfinder.goto(new GoalNear(targetPos.x, targetPos.y, targetPos.z, 2));
  console.log('Bot arrived at', bot.entity.position);

  const tStart = Date.now();
  console.log('Digging target block...');
  await bot.dig(bot.blockAt(targetPos));
  const tEnd = Date.now();
  console.log('Dig completed in', (tEnd - tStart), 'ms');

  const afterBlock = bot.blockAt(targetPos);
  console.log('Target block AFTER:', afterBlock ? afterBlock.name : 'null');

  await new Promise(r => setTimeout(r, 1000));
  console.log('Inventory after dig:', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
