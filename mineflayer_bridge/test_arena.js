
const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_ArenaProbe',
  version: '26.1',
  auth: 'offline'
});
bot.on('spawn', async () => {
  console.log('Original spawn:', bot.entity.position);
  // Teleport to arena origin
  bot.chat('/teleport @s 100 85 100');
  await new Promise(r => setTimeout(r, 1000));
  console.log('Position after teleport:', bot.entity.position);
  
  // Create a clean 15x15 platform
  bot.chat('/fill 95 80 95 115 80 115 smooth_stone');
  bot.chat('/fill 95 81 95 115 88 115 air');
  await new Promise(r => setTimeout(r, 500));
  console.log('Platform created at y=80.');

  setTimeout(() => { bot.quit(); process.exit(0); }, 1500);
});
bot.on('message', (m) => console.log('SERVER:', m.toString()));
