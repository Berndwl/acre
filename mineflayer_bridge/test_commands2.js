const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_CmdTest2',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  console.log('Spawned');
  bot.chat('/give @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 600));

  bot.chat('/clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 600));

  bot.chat('/clear @s');
  await new Promise(r => setTimeout(r, 600));

  bot.chat('/clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 600));

  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
