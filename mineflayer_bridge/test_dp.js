const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_DPTest',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  console.log('Spawned');
  bot.chat('/reload');
  await new Promise(r => setTimeout(r, 1000));
  bot.chat('/function acre:test');
  await new Promise(r => setTimeout(r, 1000));
  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
