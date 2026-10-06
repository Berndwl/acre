const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_CmdTest',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  console.log('Spawned');
  // Test give
  bot.chat('/give @s iron_nugget 3');
  await new Promise(r => setTimeout(r, 600));
  console.log('Inventory after give:', bot.inventory.items().map(i => ({ name: i.name, count: i.count })));

  // Test clear 2 items
  bot.chat('/clear @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 600));
  console.log('Inventory after clear 2:', bot.inventory.items().map(i => ({ name: i.name, count: i.count })));

  // Test clear remaining
  bot.chat('/clear @s');
  await new Promise(r => setTimeout(r, 600));
  console.log('Inventory after clear all:', bot.inventory.items().map(i => ({ name: i.name, count: i.count })));

  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
