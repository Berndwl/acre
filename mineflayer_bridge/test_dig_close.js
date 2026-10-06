const mineflayer = require('mineflayer');
const Vec3 = require('vec3');

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_CloseDig2',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  bot.chat('/teleport @s 100.5 81.0 100.5');
  await new Promise(r => setTimeout(r, 400));
  bot.chat('/clear @s');
  bot.chat('/setblock 101 81 100 dandelion');
  await new Promise(r => setTimeout(r, 600));

  const targetPos = new Vec3(101, 81, 100);
  const blockBefore = bot.blockAt(targetPos);
  console.log('Block BEFORE:', blockBefore ? blockBefore.name : 'null');

  await bot.dig(blockBefore);
  const blockAfter = bot.blockAt(targetPos);
  console.log('Block AFTER:', blockAfter ? blockAfter.name : 'null');

  await new Promise(r => setTimeout(r, 600));
  console.log('Inventory after dig:', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  bot.quit();
  process.exit(0);
});
