
const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_CheckBot',
  version: '26.1',
  auth: 'offline'
});
bot.on('login', () => console.log('LOGGED IN'));
bot.on('spawn', () => {
  console.log('SPAWNED at', bot.entity.position);
  setTimeout(() => { bot.quit(); process.exit(0); }, 1000);
});
bot.on('error', (e) => console.log('ERR:', e.message));
bot.on('kicked', (r) => console.log('KICKED:', r));
