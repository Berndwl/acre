const mineflayer = require('mineflayer');
const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: 'ACRE_ShiftTest',
  version: '26.1',
  auth: 'offline'
});

bot.on('spawn', async () => {
  console.log('Spawned');
  bot.chat('/clear @s');
  await new Promise(r => setTimeout(r, 300));
  bot.chat('/scoreboard objectives add acre_req dummy');
  bot.chat('/scoreboard players set #station1 acre_req 2'); // Initially req = 2
  await new Promise(r => setTimeout(r, 300));

  // Give 2 iron nuggets
  bot.chat('/give @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 400));

  // Function to execute station transformation via server rules
  async function interactStation() {
    bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
    await new Promise(r => setTimeout(r, 200));
    // If player has enough items matching #station1 acre_req:
    // We check: if score @s acre_count >= #station1 acre_req
    bot.chat('/execute if score @s acre_count >= #station1 acre_req run function acre:transform_success');
  }

  // But we can also do it with scoreboard operations or dynamic command!
  // Let's test with scoreboard players set:
  // Step 1: Pre-shift with req=2, player has 2
  console.log('--- PRE-SHIFT (req=2, has=2) ---');
  bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run clear @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run give @s flint 1');
  await new Promise(r => setTimeout(r, 400));
  console.log('Inventory after pre-shift transform:', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  // WORLD SHIFT: Server changes rule for #station1 to 3!
  console.log('--- WORLD SHIFT: setting req to 3 on server ---');
  bot.chat('/scoreboard players set #station1 acre_req 3');
  await new Promise(r => setTimeout(r, 300));

  // Clear flint and give 2 iron nuggets to simulate trying the old recipe
  bot.chat('/clear @s');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/give @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 400));

  console.log('--- POST-SHIFT ATTEMPT WITH 2 ITEMS (req=3, has=2) ---');
  bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run clear @s iron_nugget 2');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run give @s flint 1');
  await new Promise(r => setTimeout(r, 400));
  console.log('Inventory after failed attempt (should still have 2 iron_nuggets, 0 flint):', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  console.log('--- POST-SHIFT ATTEMPT WITH 3 ITEMS (req=3, has=3) ---');
  bot.chat('/give @s iron_nugget 1');
  await new Promise(r => setTimeout(r, 400));
  bot.chat('/execute store result score @s acre_count run clear @s iron_nugget 0');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run clear @s iron_nugget 3');
  await new Promise(r => setTimeout(r, 200));
  bot.chat('/execute if score @s acre_count >= #station1 acre_req run give @s flint 1');
  await new Promise(r => setTimeout(r, 400));
  console.log('Inventory after successful 3-item transform (should have 1 flint, 0 iron_nugget):', bot.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })));

  bot.chat('/clear @s');
  bot.quit();
  process.exit(0);
});

bot.on('message', m => console.log('MC_CHAT:', m.toString()));
