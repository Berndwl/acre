const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_ScoreTest',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  console.log('Spawned');
  bot.chat('/scoreboard objectives add acre_count dummy');
  await new Promise(r => setTimeout(r, 400));

  bot.chat('/give @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 400));

  bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 400));

  // If score matches 2..: execute clear 2 and give flint 1!
  bot.chat('/execute if score @s acre_count matches 2.. run clear @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 400));
  bot.chat('/execute if score @s acre_count matches 2.. run give @s flint 1');
  await new Promise(r => setTimeout(r, 400));

  console.log('Inventory after transformation:', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  bot.chat('/clear @s');
  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
