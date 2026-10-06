/**
 * ACRE-MF Benchmark Arena Manager & Deterministic Reset Engine
 * Manages physical Minecraft arena setup, block placements, server scoreboard variables,
 * and computes the authoritative SCENARIO_STATE_HASH.
 */

const crypto = require('crypto');
const mineflayer = require('mineflayer');
const Vec3 = require('vec3');

class ArenaManager {
  constructor(bot) {
    this.bot = bot;
    this.arenaOrigin = new Vec3(100, 80, 100);
    this.spawnPos = new Vec3(100.5, 81.0, 100.5);
  }

  async sleep(ms) {
    return new Promise(r => setTimeout(r, ms));
  }

  async resetArena(seed = 101) {
    const b = this.bot;

    // 1. Teleport to exact spawn coordinate
    b.chat(`/teleport @s ${this.spawnPos.x} ${this.spawnPos.y} ${this.spawnPos.z} 0 0`);
    await this.sleep(300);

    // 2. Clear air & build arena platform
    b.chat('/fill 95 80 95 115 80 115 smooth_stone');
    b.chat('/fill 95 81 95 115 88 115 air');
    await this.sleep(400);

    // 3. Clear inventory on server
    b.chat('/clear @s');
    await this.sleep(250);

    // 4. Place Region A physical carrier blocks
    // block_01 (dandelion): natural flora
    b.chat('/setblock 101 81 100 dandelion');
    // block_02 (cobblestone): structural terrain
    b.chat('/setblock 102 81 99 cobblestone');
    // station_01 (crafting_table): primary transformation station
    b.chat('/setblock 100 81 102 crafting_table');

    // 5. Place Region B physical carrier blocks
    // block_03 (iron_ore): scarce mineral
    b.chat('/setblock 110 81 112 iron_ore');
    // station_02 (blast_furnace): catalytic synthesis station
    b.chat('/setblock 112 81 110 blast_furnace');
    await this.sleep(400);

    // 6. Reset server-side scoreboard mechanics
    b.chat('/scoreboard objectives add acre_req dummy');
    b.chat('/scoreboard objectives add acre_count dummy');
    b.chat('/scoreboard objectives add acre_scarce dummy');
    b.chat('/scoreboard objectives add acre_state dummy');
    b.chat('/scoreboard players set #station1 acre_req 2');
    b.chat('/scoreboard players set #reserve acre_scarce 6');
    b.chat('/scoreboard players set #world_shift acre_state 0');
    await this.sleep(300);

    // 7. Verification reads directly from Minecraft
    const b01 = b.blockAt(new Vec3(101, 81, 100));
    const b02 = b.blockAt(new Vec3(102, 81, 99));
    const s01 = b.blockAt(new Vec3(100, 81, 102));
    const b03 = b.blockAt(new Vec3(110, 81, 112));
    const s02 = b.blockAt(new Vec3(112, 81, 110));

    const stateObj = {
      seed: seed,
      spawn: { x: b.entity.position.x, y: b.entity.position.y, z: b.entity.position.z },
      yaw: b.entity.yaw,
      pitch: b.entity.pitch,
      inventory: b.inventory.items().filter(i => i && i.name).map(i => ({ name: i.name, count: i.count })),
      blocks: {
        block_01: { pos: '101,81,100', type: b01 ? b01.name : 'unknown' },
        block_02: { pos: '102,81,99', type: b02 ? b02.name : 'unknown' },
        station_01: { pos: '100,81,102', type: s01 ? s01.name : 'unknown' },
        block_03: { pos: '110,81,112', type: b03 ? b03.name : 'unknown' },
        station_02: { pos: '112,81,110', type: s02 ? s02.name : 'unknown' },
      },
      server_mechanics: {
        station1_req: 2,
        scarce_reserve: 6,
        world_shift_state: 0
      }
    };

    const stateStr = JSON.stringify(stateObj);
    const hash = crypto.createHash('sha256').update(stateStr).digest('hex');
    stateObj.scenario_state_hash = hash;

    return stateObj;
  }
}

module.exports = { ArenaManager };

if (require.main === module) {
  const bot = mineflayer.createBot({
    host: '127.0.0.1',
    port: 25565,
    username: 'ACRE_ArenaTest',
    version: '26.1',
    auth: 'offline'
  });

  bot.on('spawn', async () => {
    console.log('Arena bot connected');
    const mgr = new ArenaManager(bot);
    const result = await mgr.resetArena(101);
    console.log('ARENA_RESET_RESULT:', JSON.stringify(result, null, 2));
    bot.quit();
    process.exit(0);
  });
}
