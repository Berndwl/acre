const mineflayer = require('mineflayer');
const { pathfinder, Movements, goals: { GoalBlock } } = require('mineflayer-pathfinder');
const Vec3 = require('vec3');

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_DigCollect',
  version: '26.1',
  auth: 'offline'
});

bot.loadPlugin(pathfinder);

bot.on('spawn', async () => {
  bot.chat('/teleport @s 100 81 100');
  await new Promise(r => setTimeout(r, 400));
  bot.chat('/clear @s');
  bot.chat('/setblock 102 81 100 dandelion');
  await new Promise(r => setTimeout(r, 400));

  const targetPos = new Vec3(102, 81, 100);
  const mcData = require('minecraft-data')(bot.version);
  const movements = new Movements(bot, mcData);
  bot.pathfinder.setMovements(movements);

  console.log('Digging dandelion...');
  await bot.dig(bot.blockAt(targetPos));
  console.log('Dandelion dug, walking to block to pick up drop...');
  await bot.pathfinder.goto(new GoalBlock(targetPos.x, targetPos.y, targetPos.z));
  await new Promise(r => setTimeout(r, 600));

  console.log('Inventory after pickup:', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  bot.quit();
  process.exit(0);
});
