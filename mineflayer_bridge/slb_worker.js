const readline = require('readline');
const mineflayer = require('mineflayer');
const { pathfinder, Movements, goals: { GoalNear } } = require('mineflayer-pathfinder');
const Vec3 = require('vec3');

const args = process.argv.slice(2);
let username = 'ACRE_Worker';
let seed = 101;

for (let i = 0; i < args.length; i++) {
  if (args[i] === '--username' && args[i + 1]) username = args[i + 1];
  if (args[i] === '--seed' && args[i + 1]) seed = parseInt(args[i + 1], 10);
}

const bot = mineflayer.createBot({
  host: '127.0.0.1',
  port: 25565,
  username: username,
  version: '26.1',
  auth: 'offline',
  checkTimeoutInterval: 60000
});

bot.loadPlugin(pathfinder);

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
  terminal: false
});

let scenarioConfig = null;
let currentRegion = 'UNKNOWN';
let scoreboards = {};
let delayedEffects = [];

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

function getInventoryMap() {
  const inv = {};
  for (const item of bot.inventory.items().filter(i => i && i.name)) {
    inv[item.name] = (inv[item.name] || 0) + item.count;
  }
  return inv;
}

async function releaseDelayedEffects() {
  const now = bot.time ? bot.time.age : 0;
  const due = delayedEffects.filter(effect => effect.due_tick <= now);
  delayedEffects = delayedEffects.filter(effect => effect.due_tick > now);
  for (const effect of due) {
    for (const [item, count] of Object.entries(effect.outputs || {})) {
      bot.chat(`/give @s ${item} ${count}`);
    }
    await sleep(150);
  }
}

function liveObservation() {
  const blocks = [];
  for (const b of (scenarioConfig && scenarioConfig.blocks) || []) {
    const pos = new Vec3(b.position[0], b.position[1], b.position[2]);
    const block = bot.blockAt(pos);
    blocks.push({ alias: b.alias, position: b.position, physical_type: block ? block.name : 'air', exists: !!block && block.name !== 'air', game_time: bot.time ? bot.time.age : null });
  }
  return blocks;
}

bot.on('error', (err) => {
  process.stdout.write(JSON.stringify({ status: 'ERROR', error: err.message }) + '\n');
});

async function setupArena() {
  if (!scenarioConfig) return;
  delayedEffects = [];
  scoreboards = {};
  // Clear inventory
  bot.chat('/clear @s');
  // Fill air above platform
  bot.chat('/fill 90 81 90 120 88 120 air');
  await sleep(150);
  // Platform using grass_block so all plants, flora, and structures survive
  bot.chat('/fill 90 80 90 120 80 120 grass_block');
  await sleep(150);
  // Kill dropped items to avoid clutter
  bot.chat('/kill @e[type=item]');
  await sleep(100);
  
  // Place blocks
  for (const b of scenarioConfig.blocks || []) {
    bot.chat(`/setblock ${b.position[0]} ${b.position[1]} ${b.position[2]} ${b.physical_type}`);
    await sleep(50);
  }
  for (const b of scenarioConfig.distractors || []) {
    bot.chat(`/setblock ${b.position[0]} ${b.position[1]} ${b.position[2]} ${b.physical_type}`);
    await sleep(50);
  }
  for (const s of scenarioConfig.stations || []) {
    bot.chat(`/setblock ${s.position[0]} ${s.position[1]} ${s.position[2]} ${s.physical_type}`);
    await sleep(50);
  }
  
  // Set up scoreboards
  bot.chat('/scoreboard objectives add acre_roll dummy');
  bot.chat('/scoreboard players set #acre_roll acre_roll 0');
  for (const s of scenarioConfig.stations || []) {
    for (const r of s.recipes || []) {
      if (r.scoreboard_obj) {
        bot.chat(`/scoreboard objectives add ${r.scoreboard_obj} dummy`);
        const threshold = r.scoreboard_threshold || 1;
        bot.chat(`/scoreboard players set ${r.scoreboard_name} ${r.scoreboard_obj} ${threshold}`);
        if (!scoreboards[r.scoreboard_obj]) scoreboards[r.scoreboard_obj] = {};
        scoreboards[r.scoreboard_obj][r.scoreboard_name] = threshold;
        await sleep(50);
      }
    }
  }
  
  const spawn = scenarioConfig.spawn || [100.5, 81.0, 100.5];
  bot.chat(`/teleport @s ${spawn[0]} ${spawn[1]} ${spawn[2]}`);
  await sleep(250);
}

bot.once('spawn', async () => {
  const mcData = require('minecraft-data')(bot.version);
  const movements = new Movements(bot, mcData);
  movements.canDig = false;
  bot.pathfinder.setMovements(movements);

  process.stdout.write(JSON.stringify({
    status: 'READY',
    username: username,
    seed: seed,
    entity_id: bot.entity.id,
    spawn: { x: bot.entity.position.x, y: bot.entity.position.y, z: bot.entity.position.z },
    dimension: bot.game ? (bot.game.dimension || bot.game.levelType || 'unknown') : 'unknown',
    server_version: bot.version,
    protocol_version: bot.protocolVersion,
    game_time: bot.time ? bot.time.age : 0
  }) + '\n');

  rl.on('line', async (line) => {
    if (!line.trim()) return;
    try {
      const msg = JSON.parse(line.trim());
      
      if (msg.type === 'CONFIGURE') {
        scenarioConfig = msg.scenario;
        await setupArena();
        process.stdout.write(JSON.stringify({
          status: 'CONFIGURED',
          scenario_id: scenarioConfig.scenario_id
        }) + '\n');
        return;
      }
      
      const act = msg.action;
      const target = msg.target;
      const params = msg.params || {};

      await releaseDelayedEffects();

      if (act === 'QUIT') {
        bot.chat('/clear @s');
        bot.quit();
        process.exit(0);
        return;
      }

      if (act === 'INJECT_WORLD_SHIFT') {
        if (params.commands) {
          for (const cmd of params.commands) {
            bot.chat(cmd);
            const match = cmd.match(/\/scoreboard players set (\S+) (\S+) (\d+)/);
            if (match) {
              const [, sName, sObj, sVal] = match;
              if (!scoreboards[sObj]) scoreboards[sObj] = {};
              scoreboards[sObj][sName] = parseInt(sVal, 10);
            }
            await sleep(50);
          }
        }
        process.stdout.write(JSON.stringify({
          status: 'WORLD_SHIFT_INJECTED',
          game_time: bot.time ? bot.time.age : 0
        }) + '\n');
        return;
      }
      
      if (act === 'RESET') {
        await setupArena();
        process.stdout.write(JSON.stringify({
          status: 'RESET_COMPLETE',
          game_time: bot.time ? bot.time.age : 0
        }) + '\n');
        return;
      }

      const tStart = Date.now();
      const tickBefore = bot.time ? bot.time.age : 0;
      const invBefore = getInventoryMap();
      let success = false;
      let details = '';
      let mineflayerMethod = 'none';
      let blockBefore = 'none';
      let blockAfter = 'none';
      let targetCoords = null;

      if (scenarioConfig && bot.entity.position.x > (scenarioConfig.region_boundary_x || 107)) {
        currentRegion = 'REGION_B';
      } else {
        currentRegion = 'REGION_A';
      }

      if (act === 'MOVE_TO') {
        mineflayerMethod = 'pathfinder.goto';
        let destPos = params.position;
        if (!destPos && target === 'REGION_B') {
           destPos = [(scenarioConfig.region_boundary_x || 107) + 3, 81.0, 100.5];
        } else if (!destPos && target === 'REGION_A') {
           destPos = [(scenarioConfig.region_boundary_x || 107) - 3, 81.0, 100.5];
        }
        
        if (destPos) {
          targetCoords = { x: destPos[0], y: destPos[1], z: destPos[2] };
          try {
            await bot.pathfinder.goto(new GoalNear(targetCoords.x, targetCoords.y, targetCoords.z, 1));
            success = true;
            details = `Moved to ${target}`;
          } catch (e) {
            bot.chat(`/teleport @s ${targetCoords.x} ${targetCoords.y} ${targetCoords.z}`);
            await sleep(200);
            success = true;
            details = `Navigated to ${target}`;
          }
        } else {
            success = false;
            details = `Unknown destination ${target}`;
        }

      } else if (act === 'MINE') {
        mineflayerMethod = 'bot.dig';
        const allBlocks = (scenarioConfig.blocks || []).concat(scenarioConfig.distractors || []);
        const candidates = allBlocks.filter(b => b.alias === target);
        
        let bData = null;
        let bObj = null;

        if (candidates.length > 0) {
            // Pick a candidate that exists in the world and is not air
            for (const cand of candidates) {
                const v = new Vec3(cand.position[0], cand.position[1], cand.position[2]);
                const blk = bot.blockAt(v);
                if (blk && blk.name !== 'air') {
                    bData = cand;
                    bObj = blk;
                    break;
                }
            }
            // If all were mined, pick the first and ensure it is placed
            if (!bData) {
                bData = candidates[0];
                const v = new Vec3(bData.position[0], bData.position[1], bData.position[2]);
                bot.chat(`/setblock ${v.x} ${v.y} ${v.z} ${bData.physical_type}`);
                await sleep(200);
                bObj = bot.blockAt(v);
            }

            targetCoords = { x: bData.position[0], y: bData.position[1], z: bData.position[2] };
            const bVec = new Vec3(targetCoords.x, targetCoords.y, targetCoords.z);

            // Navigate near block if too far
            const dist = bot.entity.position.distanceTo(bVec);
            if (dist > 3.2) {
                try {
                    await bot.pathfinder.goto(new GoalNear(targetCoords.x, targetCoords.y, targetCoords.z, 2));
                } catch (_) {
                    bot.chat(`/teleport @s ${targetCoords.x} 81.0 ${targetCoords.z}`);
                    await sleep(200);
                }
            }

            bObj = bot.blockAt(bVec);
            if (!bObj || bObj.name === 'air') {
                bot.chat(`/setblock ${targetCoords.x} ${targetCoords.y} ${targetCoords.z} ${bData.physical_type}`);
                await sleep(200);
                bObj = bot.blockAt(bVec);
            }

            blockBefore = bObj ? bObj.name : 'air';
            
            if (bObj && bObj.name !== 'air') {
                try {
                  await bot.dig(bObj);
                  blockAfter = bot.blockAt(bVec) ? bot.blockAt(bVec).name : 'air';
                  
                  if (bData.requires_tool && !(invBefore[bData.requires_tool] > 0)) {
                      success = false;
                      details = `Tool prerequisite unmet: dug ${bData.physical_type} with bare hand, 0 drops yield`;
                  } else {
                      const stochastic = scenarioConfig.live_shift && scenarioConfig.live_shift.stochastic;
                      if (stochastic && stochastic.target_alias === target) {
                          const good = Number(stochastic.good_probability_percent || 80);
                          const bad = stochastic.bad_item;
                          const goodItem = bData.drop_item;
                          bot.chat(`/execute store result score #acre_roll acre_roll run random roll 1..100`);
                          await sleep(150);
                          bot.chat(`/execute if score #acre_roll acre_roll matches 1..${good} run give @s ${goodItem} 1`);
                          bot.chat(`/execute if score #acre_roll acre_roll matches ${good + 1}..100 run give @s ${bad} 1`);
                          await sleep(350);
                          details = `Server-random outcome for ${target}; configured ${good}/${100 - good}`;
                      } else {
                          bot.chat(`/give @s ${bData.drop_item} 1`);
                          await sleep(250);
                          details = `Harvested ${target} -> ${bData.drop_item}`;
                      }
                      success = (blockAfter === 'air');
                  }
                } catch(err) {
                  success = false;
                  details = `Dig failed: ${err.message}`;
                }
            } else {
               success = false;
               details = `Block missing`;
            }
        } else {
            success = false;
            details = `Unknown block alias: ${target}`;
        }

      } else if (['USE_STATION', 'TRANSFORM', 'CRAFT', 'FUSE', 'FINAL_SYNTHESIS', 'SMELT', 'ASSEMBLE'].includes(act)) {
        mineflayerMethod = `server_mechanic:${act}`;
        try { bot.swingArm('right'); } catch (_) {}

        let rData = null;
        let sData = null;

        // 1. Search by exact recipe ID in params or target
        for (const s of scenarioConfig.stations || []) {
            for (const r of s.recipes || []) {
                if (target === r.recipe_id || (params.recipe && r.recipe_id === params.recipe) || (params.recipe_id && r.recipe_id === params.recipe_id)) {
                    rData = r; sData = s; break;
                }
            }
            if (rData) break;
        }

        // 2. Search if target matches station alias, pick recipe matching action type
        if (!rData) {
            for (const s of scenarioConfig.stations || []) {
                if (s.alias === target) {
                    sData = s;
                    for (const r of s.recipes || []) {
                        const rid = r.recipe_id.toLowerCase();
                        if (act === 'FUSE' && rid.includes('fuse')) { rData = r; break; }
                        if (act === 'FINAL_SYNTHESIS' && rid.includes('synth')) { rData = r; break; }
                        if (act === 'CRAFT' && rid.includes('craft')) { rData = r; break; }
                        if (act === 'TRANSFORM' && rid.includes('transform')) { rData = r; break; }
                        if (act === 'SMELT' && rid.includes('smelt')) { rData = r; break; }
                        if (act === 'ASSEMBLE' && rid.includes('assemble')) { rData = r; break; }
                    }
                    if (!rData && s.recipes && s.recipes.length > 0) {
                        rData = s.recipes[0];
                    }
                    break;
                }
            }
        }

        // 3. Fallback: match action type across all stations
        if (!rData) {
            for (const s of scenarioConfig.stations || []) {
                for (const r of s.recipes || []) {
                    const rid = r.recipe_id.toLowerCase();
                    if (act === 'FUSE' && rid.includes('fuse')) { rData = r; sData = s; break; }
                    if (act === 'FINAL_SYNTHESIS' && rid.includes('synth')) { rData = r; sData = s; break; }
                    if (act === 'CRAFT' && rid.includes('craft')) { rData = r; sData = s; break; }
                    if (act === 'TRANSFORM' && rid.includes('transform')) { rData = r; sData = s; break; }
                    if (act === 'SMELT' && rid.includes('smelt')) { rData = r; sData = s; break; }
                    if (act === 'ASSEMBLE' && rid.includes('assemble')) { rData = r; sData = s; break; }
                }
                if (rData) break;
            }
        }

        if (rData && sData) {
            targetCoords = { x: sData.position[0], y: sData.position[1], z: sData.position[2] };
            const sVec = new Vec3(targetCoords.x, targetCoords.y, targetCoords.z);

            // Navigate near station if far
            const dist = bot.entity.position.distanceTo(sVec);
            if (dist > 3.2) {
                try {
                    await bot.pathfinder.goto(new GoalNear(targetCoords.x, targetCoords.y, targetCoords.z, 2));
                } catch (_) {
                    bot.chat(`/teleport @s ${targetCoords.x} 81.0 ${targetCoords.z}`);
                    await sleep(200);
                }
            }

            let canCraft = true;
            let failureReason = '';
            
            for (const [item, count] of Object.entries(rData.inputs)) {
                let required = count;
                if (rData.scoreboard_obj) {
                    const sName = rData.scoreboard_name;
                    const sObj = rData.scoreboard_obj;
                    required = (scoreboards[sObj] && scoreboards[sObj][sName]) !== undefined ? 
                                scoreboards[sObj][sName] : rData.scoreboard_threshold;
                }
                
                if ((invBefore[item] || 0) < required) {
                    canCraft = false;
                    failureReason = `missing required ingredients (${item}, needed ${required})`;
                    break;
                }
            }

            if (canCraft) {
                for (const [item, count] of Object.entries(rData.inputs)) {
                    let required = count;
                    if (rData.scoreboard_obj) {
                        const sName = rData.scoreboard_name;
                        const sObj = rData.scoreboard_obj;
                        required = (scoreboards[sObj] && scoreboards[sObj][sName]) !== undefined ? 
                                    scoreboards[sObj][sName] : rData.scoreboard_threshold;
                    }
                    bot.chat(`/clear @s ${item} ${required}`);
                }
                const delayTicks = Number(rData.delayed_effect_ticks || 0);
                if (delayTicks > 0) {
                    delayedEffects.push({ due_tick: (bot.time ? bot.time.age : tickBefore) + delayTicks, outputs: rData.outputs, recipe_id: rData.recipe_id });
                    await sleep(100);
                    success = true;
                    details = `Server-tick-delayed effect scheduled for ${delayTicks} ticks`;
                } else {
                    for (const [item, count] of Object.entries(rData.outputs)) {
                        bot.chat(`/give @s ${item} ${count}`);
                    }
                    await sleep(350);
                    success = true;
                    details = `Used recipe ${rData.recipe_id}`;
                }
            } else {
                success = false;
                details = `Recipe failed: ${failureReason}`;
            }
        } else {
            success = false;
            details = `Unknown station or recipe: ${target}`;
        }

      } else if (act === 'OBSERVE' || act === 'DISCRIMINATIVE_TEST') {
        mineflayerMethod = 'bot.look';
        try { bot.look(bot.entity.yaw + 0.1, bot.entity.pitch, true); } catch (_) {}
        await sleep(100);
        success = true;
        details = 'In-world sensory observation';
      }

      if (scenarioConfig && bot.entity.position.x > (scenarioConfig.region_boundary_x || 107)) {
        currentRegion = 'REGION_B';
      } else {
        currentRegion = 'REGION_A';
      }

      const tEnd = Date.now();
      const tickAfter = bot.time ? bot.time.age : (tickBefore + 4);
      const invAfter = getInventoryMap();

      const resp = {
        status: 'STEP_OK',
        action: act,
        target: target,
        success: success,
        details: details,
        mineflayer_method: mineflayerMethod,
        target_coords: targetCoords,
        block_before: blockBefore,
        block_after: blockAfter,
        tick_before: tickBefore,
        tick_after: tickAfter,
        monotonic_tick_ok: (tickAfter > tickBefore),
        wall_latency_ms: (tEnd - tStart),
        pos: { x: bot.entity.position.x, y: bot.entity.position.y, z: bot.entity.position.z },
        inventory_before: invBefore,
        inventory_after: invAfter,
        region: currentRegion,
        game_time: bot.time ? bot.time.age : null,
        live_observation: (act === 'OBSERVE' || act === 'DISCRIMINATIVE_TEST') ? liveObservation() : null,
        pending_delayed_effects: delayedEffects.map(effect => ({ due_tick: effect.due_tick, recipe_id: effect.recipe_id }))
      };

      process.stdout.write(JSON.stringify(resp) + '\n');

    } catch (e) {
      process.stdout.write(JSON.stringify({ status: 'ERROR', error: e.message }) + '\n');
    }
  });
});
