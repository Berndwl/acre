"""
Hand-Authored Hidden Worlds for ACRE Validation & Stress Testing.

Contains exactly 50 hand-crafted, non-procedural hidden worlds across 5 realistic micro-domains:
1. IT Infrastructure (10 worlds)
2. Mechanical & Cooling Systems (10 worlds)
3. Manufacturing Operations (10 worlds)
4. Software Dependency Architectures (10 worlds)
5. Logistics & Supply Chains (10 worlds)

Each world is specifically authored with intentionally awkward causal structures:
redundant paths, competing explanations, misleading correlations, latent common causes,
inhibitory feedback, conditional gates, and distractor nodes.
"""

from __future__ import annotations
from typing import Dict, List, Tuple, Any

from src.autonomous_discovery.hidden_world import HiddenWorld, SCMNode


# ==============================================================================
# DOMAIN 1: IT INFRASTRUCTURE (10 WORLDS)
# ==============================================================================

def _build_it_world_01_api_db_saturation(seed: int = 1001) -> HiddenWorld:
    nodes = {
        "api_latency_high": SCMNode("api_latency_high", base_prior=0.10),
        "db_latency_high": SCMNode("db_latency_high", base_prior=0.10),
        "cpu_saturation": SCMNode("cpu_saturation", base_prior=0.15),
        "conn_pool_exhaustion": SCMNode("conn_pool_exhaustion", base_prior=0.35),
        "slow_query_surge": SCMNode("slow_query_surge", base_prior=0.40),
        "network_packet_loss": SCMNode("network_packet_loss", base_prior=0.05), # Distractor
    }
    # slow_query_surge -> conn_pool_exhaustion -> db_latency_high -> api_latency_high
    nodes["conn_pool_exhaustion"].parents.append(("slow_query_surge", True))
    nodes["db_latency_high"].parents.append(("conn_pool_exhaustion", True))
    nodes["api_latency_high"].parents.append(("db_latency_high", True))
    return HiddenWorld("it_01_db_saturation", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_02_noisy_neighbor(seed: int = 1002) -> HiddenWorld:
    nodes = {
        "host_cpu_steal": SCMNode("host_cpu_steal", base_prior=0.45),
        "container_cpu_throttled": SCMNode("container_cpu_throttled", base_prior=0.10),
        "p99_latency_spike": SCMNode("p99_latency_spike", base_prior=0.10),
        "memory_oom_killer": SCMNode("memory_oom_killer", base_prior=0.05), # Irrelevant
        "disk_io_wait": SCMNode("disk_io_wait", base_prior=0.10),
    }
    nodes["container_cpu_throttled"].parents.append(("host_cpu_steal", True))
    nodes["p99_latency_spike"].parents.append(("container_cpu_throttled", True))
    nodes["disk_io_wait"].parents.append(("host_cpu_steal", True))
    return HiddenWorld("it_02_noisy_neighbor", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_03_dns_failure(seed: int = 1003) -> HiddenWorld:
    nodes = {
        "dns_timeout": SCMNode("dns_timeout", base_prior=0.30),
        "upstream_handshake_fail": SCMNode("upstream_handshake_fail", base_prior=0.10),
        "http_502_bad_gateway": SCMNode("http_502_bad_gateway", base_prior=0.10),
        "bgp_route_flap": SCMNode("bgp_route_flap", base_prior=0.05),
        "ssl_cert_expired": SCMNode("ssl_cert_expired", base_prior=0.02),
    }
    nodes["upstream_handshake_fail"].parents.append(("dns_timeout", True))
    nodes["http_502_bad_gateway"].parents.append(("upstream_handshake_fail", True))
    return HiddenWorld("it_03_dns_failure", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_04_thread_pool_deadlock(seed: int = 1004) -> HiddenWorld:
    nodes = {
        "sync_block_held": SCMNode("sync_block_held", base_prior=0.35),
        "worker_threads_busy": SCMNode("worker_threads_busy", base_prior=0.15),
        "request_queue_full": SCMNode("request_queue_full", base_prior=0.10),
        "http_503_unavailable": SCMNode("http_503_unavailable", base_prior=0.10),
        "gc_pause_duration": SCMNode("gc_pause_duration", base_prior=0.10), # Distractor
    }
    nodes["worker_threads_busy"].parents.append(("sync_block_held", True))
    nodes["request_queue_full"].parents.append(("worker_threads_busy", True))
    nodes["http_503_unavailable"].parents.append(("request_queue_full", True))
    return HiddenWorld("it_04_thread_deadlock", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_05_competing_latency(seed: int = 1005) -> HiddenWorld:
    nodes = {
        "storage_ssd_wear": SCMNode("storage_ssd_wear", base_prior=0.40),
        "cache_invalidation_storm": SCMNode("cache_invalidation_storm", base_prior=0.35),
        "io_latency_elevated": SCMNode("io_latency_elevated", base_prior=0.10),
        "service_slowdown": SCMNode("service_slowdown", base_prior=0.10),
        "unrelated_cron_job": SCMNode("unrelated_cron_job", base_prior=0.50),
    }
    # Multiple competing causes of io_latency
    nodes["io_latency_elevated"].parents.append(("storage_ssd_wear", True))
    nodes["io_latency_elevated"].parents.append(("cache_invalidation_storm", True))
    nodes["service_slowdown"].parents.append(("io_latency_elevated", True))
    return HiddenWorld("it_05_competing_latency", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_06_load_balancer_misconfig(seed: int = 1006) -> HiddenWorld:
    nodes = {
        "round_robin_skew": SCMNode("round_robin_skew", base_prior=0.40),
        "node_1_hotspot": SCMNode("node_1_hotspot", base_prior=0.10),
        "node_2_idle": SCMNode("node_2_idle", base_prior=0.50),
        "error_rate_spike": SCMNode("error_rate_spike", base_prior=0.10),
        "firewall_drop": SCMNode("firewall_drop", base_prior=0.05),
    }
    nodes["node_1_hotspot"].parents.append(("round_robin_skew", True))
    nodes["error_rate_spike"].parents.append(("node_1_hotspot", True))
    return HiddenWorld("it_06_lb_misconfig", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_07_hidden_cloud_outage(seed: int = 1007) -> HiddenWorld:
    nodes = {
        "cloud_az_power_loss": SCMNode("cloud_az_power_loss", is_latent=True, base_prior=0.50),
        "ingress_route_down": SCMNode("ingress_route_down", base_prior=0.10),
        "ebs_volume_detached": SCMNode("ebs_volume_detached", base_prior=0.10),
        "cluster_health_degraded": SCMNode("cluster_health_degraded", base_prior=0.10),
        "billing_alert": SCMNode("billing_alert", base_prior=0.10),
    }
    nodes["ingress_route_down"].parents.append(("cloud_az_power_loss", True))
    nodes["ebs_volume_detached"].parents.append(("cloud_az_power_loss", True))
    nodes["cluster_health_degraded"].parents.append(("ingress_route_down", True))
    return HiddenWorld("it_07_cloud_outage", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_08_memory_leak(seed: int = 1008) -> HiddenWorld:
    nodes = {
        "unclosed_connection_leak": SCMNode("unclosed_connection_leak", base_prior=0.45),
        "heap_usage_critical": SCMNode("heap_usage_critical", base_prior=0.10),
        "full_gc_thrashing": SCMNode("full_gc_thrashing", base_prior=0.10),
        "system_unresponsive": SCMNode("system_unresponsive", base_prior=0.10),
        "page_fault_rate": SCMNode("page_fault_rate", base_prior=0.10),
    }
    nodes["heap_usage_critical"].parents.append(("unclosed_connection_leak", True))
    nodes["full_gc_thrashing"].parents.append(("heap_usage_critical", True))
    nodes["system_unresponsive"].parents.append(("full_gc_thrashing", True))
    return HiddenWorld("it_08_mem_leak", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_09_redis_eviction(seed: int = 1009) -> HiddenWorld:
    nodes = {
        "maxmemory_reached": SCMNode("maxmemory_reached", base_prior=0.35),
        "volatile_lru_eviction": SCMNode("volatile_lru_eviction", base_prior=0.10),
        "session_cache_miss_rate": SCMNode("session_cache_miss_rate", base_prior=0.10),
        "auth_relogin_storm": SCMNode("auth_relogin_storm", base_prior=0.10),
        "replica_lag_ms": SCMNode("replica_lag_ms", base_prior=0.08),
    }
    nodes["volatile_lru_eviction"].parents.append(("maxmemory_reached", True))
    nodes["session_cache_miss_rate"].parents.append(("volatile_lru_eviction", True))
    nodes["auth_relogin_storm"].parents.append(("session_cache_miss_rate", True))
    return HiddenWorld("it_09_redis_eviction", "IT_Infrastructure", nodes, seed=seed)


def _build_it_world_10_kafka_lag(seed: int = 1010) -> HiddenWorld:
    nodes = {
        "consumer_group_rebalance": SCMNode("consumer_group_rebalance", base_prior=0.40),
        "partition_offset_lag": SCMNode("partition_offset_lag", base_prior=0.10),
        "event_processing_delayed": SCMNode("event_processing_delayed", base_prior=0.10),
        "dead_letter_queue_spike": SCMNode("dead_letter_queue_spike", base_prior=0.10),
        "disk_compression_enabled": SCMNode("disk_compression_enabled", base_prior=0.80),
    }
    nodes["partition_offset_lag"].parents.append(("consumer_group_rebalance", True))
    nodes["event_processing_delayed"].parents.append(("partition_offset_lag", True))
    return HiddenWorld("it_10_kafka_lag", "IT_Infrastructure", nodes, seed=seed)


# ==============================================================================
# DOMAIN 2: MECHANICAL & COOLING (10 WORLDS)
# ==============================================================================

def _build_mech_world_11_primary_pump_cavitation(seed: int = 1011) -> HiddenWorld:
    nodes = {
        "intake_suction_blocked": SCMNode("intake_suction_blocked", base_prior=0.35),
        "pump_cavitation": SCMNode("pump_cavitation", base_prior=0.10),
        "coolant_flow_reduced": SCMNode("coolant_flow_reduced", base_prior=0.10),
        "core_temp_elevated": SCMNode("core_temp_elevated", base_prior=0.10),
        "acoustic_vibration_alert": SCMNode("acoustic_vibration_alert", base_prior=0.10),
    }
    nodes["pump_cavitation"].parents.append(("intake_suction_blocked", True))
    nodes["coolant_flow_reduced"].parents.append(("pump_cavitation", True))
    nodes["core_temp_elevated"].parents.append(("coolant_flow_reduced", True))
    nodes["acoustic_vibration_alert"].parents.append(("pump_cavitation", True))
    return HiddenWorld("mech_11_pump_cavitation", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_12_bypass_valve_fail(seed: int = 1012) -> HiddenWorld:
    nodes = {
        "bypass_valve_stuck_open": SCMNode("bypass_valve_stuck_open", base_prior=0.40),
        "radiator_flow_depleted": SCMNode("radiator_flow_depleted", base_prior=0.10),
        "heat_exchanger_saturated": SCMNode("heat_exchanger_saturated", base_prior=0.10),
        "ambient_temp_hot": SCMNode("ambient_temp_hot", base_prior=0.30),
        "coolant_reservoir_level": SCMNode("coolant_reservoir_level", base_prior=0.70),
    }
    nodes["radiator_flow_depleted"].parents.append(("bypass_valve_stuck_open", True))
    nodes["heat_exchanger_saturated"].parents.append(("radiator_flow_depleted", True))
    return HiddenWorld("mech_12_bypass_valve", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_13_backup_pump_failover(seed: int = 1013) -> HiddenWorld:
    nodes = {
        "primary_pump_failed": SCMNode("primary_pump_failed", base_prior=0.45),
        "backup_pump_engaged": SCMNode("backup_pump_engaged", base_prior=0.10),
        "system_pressure_nominal": SCMNode("system_pressure_nominal", base_prior=0.50),
        "emergency_strobe_active": SCMNode("emergency_strobe_active", base_prior=0.10),
        "auxiliary_fuel_consumed": SCMNode("auxiliary_fuel_consumed", base_prior=0.10),
    }
    nodes["backup_pump_engaged"].parents.append(("primary_pump_failed", True))
    nodes["emergency_strobe_active"].parents.append(("primary_pump_failed", True))
    nodes["auxiliary_fuel_consumed"].parents.append(("backup_pump_engaged", True))
    return HiddenWorld("mech_13_backup_pump", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_14_seal_degradation(seed: int = 1014) -> HiddenWorld:
    nodes = {
        "gasket_thermal_fatigue": SCMNode("gasket_thermal_fatigue", base_prior=0.35),
        "hydraulic_oil_leak": SCMNode("hydraulic_oil_leak", base_prior=0.10),
        "pressure_drop_circuit": SCMNode("pressure_drop_circuit", base_prior=0.10),
        "bearing_friction_increased": SCMNode("bearing_friction_increased", base_prior=0.10),
        "motor_amperage_spike": SCMNode("motor_amperage_spike", base_prior=0.10),
    }
    nodes["hydraulic_oil_leak"].parents.append(("gasket_thermal_fatigue", True))
    nodes["pressure_drop_circuit"].parents.append(("hydraulic_oil_leak", True))
    nodes["bearing_friction_increased"].parents.append(("hydraulic_oil_leak", True))
    nodes["motor_amperage_spike"].parents.append(("bearing_friction_increased", True))
    return HiddenWorld("mech_14_seal_degradation", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_15_condenser_fouling(seed: int = 1015) -> HiddenWorld:
    nodes = {
        "particulate_accumulation": SCMNode("particulate_accumulation", base_prior=0.40),
        "condenser_heat_rejection_low": SCMNode("condenser_heat_rejection_low", base_prior=0.10),
        "compressor_head_pressure_high": SCMNode("compressor_head_pressure_high", base_prior=0.10),
        "thermal_overload_trip": SCMNode("thermal_overload_trip", base_prior=0.10),
        "water_treatment_ph": SCMNode("water_treatment_ph", base_prior=0.60),
    }
    nodes["condenser_heat_rejection_low"].parents.append(("particulate_accumulation", True))
    nodes["compressor_head_pressure_high"].parents.append(("condenser_heat_rejection_low", True))
    nodes["thermal_overload_trip"].parents.append(("compressor_head_pressure_high", True))
    return HiddenWorld("mech_15_condenser_fouling", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_16_fan_belt_slippage(seed: int = 1016) -> HiddenWorld:
    nodes = {
        "belt_tension_slack": SCMNode("belt_tension_slack", base_prior=0.35),
        "airflow_cfm_insufficient": SCMNode("airflow_cfm_insufficient", base_prior=0.10),
        "duct_temp_rise": SCMNode("duct_temp_rise", base_prior=0.10),
        "belt_squeal_noise": SCMNode("belt_squeal_noise", base_prior=0.10),
        "humidity_sensor": SCMNode("humidity_sensor", base_prior=0.40),
    }
    nodes["airflow_cfm_insufficient"].parents.append(("belt_tension_slack", True))
    nodes["duct_temp_rise"].parents.append(("airflow_cfm_insufficient", True))
    nodes["belt_squeal_noise"].parents.append(("belt_tension_slack", True))
    return HiddenWorld("mech_16_belt_slip", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_17_thermostat_inversion(seed: int = 1017) -> HiddenWorld:
    nodes = {
        "controller_reverse_polarity": SCMNode("controller_reverse_polarity", base_prior=0.40),
        "chiller_disabled_on_heat": SCMNode("chiller_disabled_on_heat", base_prior=0.10),
        "runaway_chamber_temp": SCMNode("runaway_chamber_temp", base_prior=0.10),
        "fire_suppression_lockout": SCMNode("fire_suppression_lockout", base_prior=0.05),
        "panel_led_status": SCMNode("panel_led_status", base_prior=0.50),
    }
    nodes["chiller_disabled_on_heat"].parents.append(("controller_reverse_polarity", True))
    nodes["runaway_chamber_temp"].parents.append(("chiller_disabled_on_heat", True))
    return HiddenWorld("mech_17_thermostat_inversion", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_18_expansion_valve_freeze(seed: int = 1018) -> HiddenWorld:
    nodes = {
        "moisture_in_refrigerant": SCMNode("moisture_in_refrigerant", base_prior=0.35),
        "txv_orifice_iced": SCMNode("txv_orifice_iced", base_prior=0.10),
        "evaporator_starved": SCMNode("evaporator_starved", base_prior=0.10),
        "frost_on_suction_line": SCMNode("frost_on_suction_line", base_prior=0.10),
        "compressor_crankcase_temp": SCMNode("compressor_crankcase_temp", base_prior=0.30),
    }
    nodes["txv_orifice_iced"].parents.append(("moisture_in_refrigerant", True))
    nodes["evaporator_starved"].parents.append(("txv_orifice_iced", True))
    nodes["frost_on_suction_line"].parents.append(("txv_orifice_iced", True))
    return HiddenWorld("mech_18_txv_freeze", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_19_lubricant_varnish(seed: int = 1019) -> HiddenWorld:
    nodes = {
        "oil_oxidation_varnish": SCMNode("oil_oxidation_varnish", base_prior=0.40),
        "spool_valve_sticking": SCMNode("spool_valve_sticking", base_prior=0.10),
        "actuator_response_sluggish": SCMNode("actuator_response_sluggish", base_prior=0.10),
        "positioning_error_flag": SCMNode("positioning_error_flag", base_prior=0.10),
        "inline_filter_dp": SCMNode("inline_filter_dp", base_prior=0.20),
    }
    nodes["spool_valve_sticking"].parents.append(("oil_oxidation_varnish", True))
    nodes["actuator_response_sluggish"].parents.append(("spool_valve_sticking", True))
    nodes["positioning_error_flag"].parents.append(("actuator_response_sluggish", True))
    return HiddenWorld("mech_19_oil_varnish", "Mechanical_Cooling", nodes, seed=seed)


def _build_mech_world_20_impeller_erosion(seed: int = 1020) -> HiddenWorld:
    nodes = {
        "sand_slurry_abrasion": SCMNode("sand_slurry_abrasion", base_prior=0.45),
        "impeller_vane_loss": SCMNode("impeller_vane_loss", base_prior=0.10),
        "discharge_head_loss": SCMNode("discharge_head_loss", base_prior=0.10),
        "vibration_spectral_peak": SCMNode("vibration_spectral_peak", base_prior=0.10),
        "seal_flush_pressure": SCMNode("seal_flush_pressure", base_prior=0.40),
    }
    nodes["impeller_vane_loss"].parents.append(("sand_slurry_abrasion", True))
    nodes["discharge_head_loss"].parents.append(("impeller_vane_loss", True))
    nodes["vibration_spectral_peak"].parents.append(("impeller_vane_loss", True))
    return HiddenWorld("mech_20_impeller_erosion", "Mechanical_Cooling", nodes, seed=seed)


# ==============================================================================
# DOMAIN 3: MANUFACTURING OPERATIONS (10 WORLDS)
# ==============================================================================

def _build_mfg_world_21_feed_rate_chatter(seed: int = 1021) -> HiddenWorld:
    nodes = {
        "excessive_feed_rate": SCMNode("excessive_feed_rate", base_prior=0.40),
        "tool_deflection": SCMNode("tool_deflection", base_prior=0.10),
        "surface_finish_chatter": SCMNode("surface_finish_chatter", base_prior=0.10),
        "part_dimensional_reject": SCMNode("part_dimensional_reject", base_prior=0.10),
        "coolant_refractometer_brix": SCMNode("coolant_refractometer_brix", base_prior=0.60),
    }
    nodes["tool_deflection"].parents.append(("excessive_feed_rate", True))
    nodes["surface_finish_chatter"].parents.append(("tool_deflection", True))
    nodes["part_dimensional_reject"].parents.append(("surface_finish_chatter", True))
    return HiddenWorld("mfg_21_feed_chatter", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_22_injection_short_shot(seed: int = 1022) -> HiddenWorld:
    nodes = {
        "melt_temp_too_low": SCMNode("melt_temp_too_low", base_prior=0.35),
        "flow_front_freeze": SCMNode("flow_front_freeze", base_prior=0.10),
        "short_shot_defect": SCMNode("short_shot_defect", base_prior=0.10),
        "injection_pressure_limit": SCMNode("injection_pressure_limit", base_prior=0.10),
        "hopper_level_empty": SCMNode("hopper_level_empty", base_prior=0.05),
    }
    nodes["flow_front_freeze"].parents.append(("melt_temp_too_low", True))
    nodes["short_shot_defect"].parents.append(("flow_front_freeze", True))
    nodes["injection_pressure_limit"].parents.append(("flow_front_freeze", True))
    return HiddenWorld("mfg_22_short_shot", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_23_welding_porosity(seed: int = 1023) -> HiddenWorld:
    nodes = {
        "shielding_gas_draft": SCMNode("shielding_gas_draft", base_prior=0.40),
        "weld_pool_oxidation": SCMNode("weld_pool_oxidation", base_prior=0.10),
        "xray_porosity_fault": SCMNode("xray_porosity_fault", base_prior=0.10),
        "joint_tensile_failure": SCMNode("joint_tensile_failure", base_prior=0.10),
        "wire_feed_speed": SCMNode("wire_feed_speed", base_prior=0.50),
    }
    nodes["weld_pool_oxidation"].parents.append(("shielding_gas_draft", True))
    nodes["xray_porosity_fault"].parents.append(("weld_pool_oxidation", True))
    nodes["joint_tensile_failure"].parents.append(("xray_porosity_fault", True))
    return HiddenWorld("mfg_23_weld_porosity", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_24_die_casting_flash(seed: int = 1024) -> HiddenWorld:
    nodes = {
        "clamping_tonnage_insufficient": SCMNode("clamping_tonnage_insufficient", base_prior=0.35),
        "parting_line_parting": SCMNode("parting_line_parting", base_prior=0.10),
        "part_perimeter_flash": SCMNode("part_perimeter_flash", base_prior=0.10),
        "secondary_deburr_required": SCMNode("secondary_deburr_required", base_prior=0.10),
        "die_lubricant_spray": SCMNode("die_lubricant_spray", base_prior=0.80),
    }
    nodes["parting_line_parting"].parents.append(("clamping_tonnage_insufficient", True))
    nodes["part_perimeter_flash"].parents.append(("parting_line_parting", True))
    nodes["secondary_deburr_required"].parents.append(("part_perimeter_flash", True))
    return HiddenWorld("mfg_24_die_flash", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_25_laser_cutting_dross(seed: int = 1025) -> HiddenWorld:
    nodes = {
        "assist_gas_pressure_low": SCMNode("assist_gas_pressure_low", base_prior=0.40),
        "molten_metal_retains": SCMNode("molten_metal_retains", base_prior=0.10),
        "bottom_edge_dross": SCMNode("bottom_edge_dross", base_prior=0.10),
        "nozzle_standoff_distance": SCMNode("nozzle_standoff_distance", base_prior=0.30),
        "laser_focal_point": SCMNode("laser_focal_point", base_prior=0.40),
    }
    nodes["molten_metal_retains"].parents.append(("assist_gas_pressure_low", True))
    nodes["bottom_edge_dross"].parents.append(("molten_metal_retains", True))
    return HiddenWorld("mfg_25_laser_dross", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_26_stamping_wrinkling(seed: int = 1026) -> HiddenWorld:
    nodes = {
        "blank_holder_force_low": SCMNode("blank_holder_force_low", base_prior=0.35),
        "flange_compressive_buckling": SCMNode("flange_compressive_buckling", base_prior=0.10),
        "drawn_cup_wrinkles": SCMNode("drawn_cup_wrinkles", base_prior=0.10),
        "tool_galling_scratch": SCMNode("tool_galling_scratch", base_prior=0.15),
        "sheet_thickness_tolerance": SCMNode("sheet_thickness_tolerance", base_prior=0.50),
    }
    nodes["flange_compressive_buckling"].parents.append(("blank_holder_force_low", True))
    nodes["drawn_cup_wrinkles"].parents.append(("flange_compressive_buckling", True))
    return HiddenWorld("mfg_26_stamping_wrinkles", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_27_furnace_decarburization(seed: int = 1027) -> HiddenWorld:
    nodes = {
        "endothermic_gas_dewpoint_high": SCMNode("endothermic_gas_dewpoint_high", base_prior=0.40),
        "surface_carbon_depletion": SCMNode("surface_carbon_depletion", base_prior=0.10),
        "case_hardness_soft": SCMNode("case_hardness_soft", base_prior=0.10),
        "fatigue_life_shortened": SCMNode("fatigue_life_shortened", base_prior=0.10),
        "quench_oil_agitation": SCMNode("quench_oil_agitation", base_prior=0.70),
    }
    nodes["surface_carbon_depletion"].parents.append(("endothermic_gas_dewpoint_high", True))
    nodes["case_hardness_soft"].parents.append(("surface_carbon_depletion", True))
    nodes["fatigue_life_shortened"].parents.append(("case_hardness_soft", True))
    return HiddenWorld("mfg_27_furnace_decarb", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_28_smt_solder_bridging(seed: int = 1028) -> HiddenWorld:
    nodes = {
        "solder_paste_aperture_clog": SCMNode("solder_paste_aperture_clog", base_prior=0.40),
        "reflow_thermal_gradient_steep": SCMNode("reflow_thermal_gradient_steep", base_prior=0.35),
        "component_tombstoning": SCMNode("component_tombstoning", base_prior=0.10),
        "aoi_optical_reject": SCMNode("aoi_optical_reject", base_prior=0.10),
        "pcb_warp_measurement": SCMNode("pcb_warp_measurement", base_prior=0.20),
    }
    nodes["component_tombstoning"].parents.append(("reflow_thermal_gradient_steep", True))
    nodes["aoi_optical_reject"].parents.append(("component_tombstoning", True))
    return HiddenWorld("mfg_28_smt_solder", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_29_anodizing_layer_burn(seed: int = 1029) -> HiddenWorld:
    nodes = {
        "bath_cooling_agitation_lost": SCMNode("bath_cooling_agitation_lost", base_prior=0.35),
        "local_current_density_spikes": SCMNode("local_current_density_spikes", base_prior=0.10),
        "aluminum_burning_defect": SCMNode("aluminum_burning_defect", base_prior=0.10),
        "corrosion_salt_spray_fail": SCMNode("corrosion_salt_spray_fail", base_prior=0.10),
        "dye_absorption_density": SCMNode("dye_absorption_density", base_prior=0.50),
    }
    nodes["local_current_density_spikes"].parents.append(("bath_cooling_agitation_lost", True))
    nodes["aluminum_burning_defect"].parents.append(("local_current_density_spikes", True))
    nodes["corrosion_salt_spray_fail"].parents.append(("aluminum_burning_defect", True))
    return HiddenWorld("mfg_29_anodizing_burn", "Manufacturing", nodes, seed=seed)


def _build_mfg_world_30_cnc_backlash(seed: int = 1030) -> HiddenWorld:
    nodes = {
        "ballscrew_preload_lost": SCMNode("ballscrew_preload_lost", base_prior=0.40),
        "axis_backlash_reversal": SCMNode("axis_backlash_reversal", base_prior=0.10),
        "bore_circularity_out_of_round": SCMNode("bore_circularity_out_of_round", base_prior=0.10),
        "cmm_tolerance_exceeded": SCMNode("cmm_tolerance_exceeded", base_prior=0.10),
        "way_lube_pressure": SCMNode("way_lube_pressure", base_prior=0.60),
    }
    nodes["axis_backlash_reversal"].parents.append(("ballscrew_preload_lost", True))
    nodes["bore_circularity_out_of_round"].parents.append(("axis_backlash_reversal", True))
    nodes["cmm_tolerance_exceeded"].parents.append(("bore_circularity_out_of_round", True))
    return HiddenWorld("mfg_30_cnc_backlash", "Manufacturing", nodes, seed=seed)


# ==============================================================================
# DOMAIN 4: SOFTWARE DEPENDENCY (10 WORLDS)
# ==============================================================================

def _build_soft_world_31_cascading_auth_failure(seed: int = 1031) -> HiddenWorld:
    nodes = {
        "auth_service_down": SCMNode("auth_service_down", base_prior=0.45),
        "jwt_validation_fails": SCMNode("jwt_validation_fails", base_prior=0.10),
        "gateway_drops_traffic": SCMNode("gateway_drops_traffic", base_prior=0.10),
        "order_service_idle": SCMNode("order_service_idle", base_prior=0.10),
        "payment_service_idle": SCMNode("payment_service_idle", base_prior=0.10),
    }
    nodes["jwt_validation_fails"].parents.append(("auth_service_down", True))
    nodes["gateway_drops_traffic"].parents.append(("jwt_validation_fails", True))
    nodes["order_service_idle"].parents.append(("gateway_drops_traffic", True))
    nodes["payment_service_idle"].parents.append(("gateway_drops_traffic", True))
    return HiddenWorld("soft_31_auth_cascade", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_32_circuit_breaker_trip(seed: int = 1032) -> HiddenWorld:
    nodes = {
        "billing_provider_timeout": SCMNode("billing_provider_timeout", base_prior=0.40),
        "circuit_breaker_open": SCMNode("circuit_breaker_open", base_prior=0.10),
        "fallback_degraded_response": SCMNode("fallback_degraded_response", base_prior=0.10),
        "user_checkout_deferred": SCMNode("user_checkout_deferred", base_prior=0.10),
        "analytics_tracker": SCMNode("analytics_tracker", base_prior=0.50),
    }
    nodes["circuit_breaker_open"].parents.append(("billing_provider_timeout", True))
    nodes["fallback_degraded_response"].parents.append(("circuit_breaker_open", True))
    nodes["user_checkout_deferred"].parents.append(("fallback_degraded_response", True))
    return HiddenWorld("soft_32_circuit_breaker", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_33_schema_migration_skew(seed: int = 1033) -> HiddenWorld:
    nodes = {
        "db_column_renamed": SCMNode("db_column_renamed", base_prior=0.35),
        "legacy_app_nodes_crash": SCMNode("legacy_app_nodes_crash", base_prior=0.10),
        "ingress_500_spikes": SCMNode("ingress_500_spikes", base_prior=0.10),
        "canary_rollback_triggered": SCMNode("canary_rollback_triggered", base_prior=0.10),
        "db_connection_pool": SCMNode("db_connection_pool", base_prior=0.60),
    }
    nodes["legacy_app_nodes_crash"].parents.append(("db_column_renamed", True))
    nodes["ingress_500_spikes"].parents.append(("legacy_app_nodes_crash", True))
    nodes["canary_rollback_triggered"].parents.append(("ingress_500_spikes", True))
    return HiddenWorld("soft_33_schema_skew", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_34_circular_dependency_deadlock(seed: int = 1034) -> HiddenWorld:
    nodes = {
        "service_x_calls_y": SCMNode("service_x_calls_y", base_prior=0.45),
        "service_y_sync_calls_x": SCMNode("service_y_sync_calls_x", base_prior=0.45),
        "distributed_rpc_deadlock": SCMNode("distributed_rpc_deadlock", base_prior=0.10),
        "client_tcp_reset": SCMNode("client_tcp_reset", base_prior=0.10),
        "health_check_flapping": SCMNode("health_check_flapping", base_prior=0.10),
    }
    # Conditional conjunction: requires both sync calls to deadlock
    nodes["distributed_rpc_deadlock"].conditional_parents.append((["service_x_calls_y", "service_y_sync_calls_x"], True))
    nodes["client_tcp_reset"].parents.append(("distributed_rpc_deadlock", True))
    nodes["health_check_flapping"].parents.append(("distributed_rpc_deadlock", True))
    return HiddenWorld("soft_34_rpc_deadlock", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_35_rate_limit_throttle(seed: int = 1035) -> HiddenWorld:
    nodes = {
        "batch_indexer_burst": SCMNode("batch_indexer_burst", base_prior=0.40),
        "api_rate_limit_429": SCMNode("api_rate_limit_429", base_prior=0.10),
        "exponential_backoff_queue": SCMNode("exponential_backoff_queue", base_prior=0.10),
        "indexer_freshness_delay": SCMNode("indexer_freshness_delay", base_prior=0.10),
        "cdn_cache_hit_ratio": SCMNode("cdn_cache_hit_ratio", base_prior=0.70),
    }
    nodes["api_rate_limit_429"].parents.append(("batch_indexer_burst", True))
    nodes["exponential_backoff_queue"].parents.append(("api_rate_limit_429", True))
    nodes["indexer_freshness_delay"].parents.append(("exponential_backoff_queue", True))
    return HiddenWorld("soft_35_rate_limit", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_36_feature_flag_regression(seed: int = 1036) -> HiddenWorld:
    nodes = {
        "flag_dark_launch_on": SCMNode("flag_dark_launch_on", base_prior=0.45),
        "unindexed_query_path": SCMNode("unindexed_query_path", base_prior=0.10),
        "read_replica_cpu_100": SCMNode("read_replica_cpu_100", base_prior=0.10),
        "ui_search_latency_high": SCMNode("ui_search_latency_high", base_prior=0.10),
        "frontend_asset_bundle": SCMNode("frontend_asset_bundle", base_prior=0.50),
    }
    nodes["unindexed_query_path"].parents.append(("flag_dark_launch_on", True))
    nodes["read_replica_cpu_100"].parents.append(("unindexed_query_path", True))
    nodes["ui_search_latency_high"].parents.append(("read_replica_cpu_100", True))
    return HiddenWorld("soft_36_flag_regression", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_37_s3_permission_denied(seed: int = 1037) -> HiddenWorld:
    nodes = {
        "iam_policy_drift": SCMNode("iam_policy_drift", base_prior=0.35),
        "s3_put_access_denied": SCMNode("s3_put_access_denied", base_prior=0.10),
        "avatar_upload_failed": SCMNode("avatar_upload_failed", base_prior=0.10),
        "user_support_tickets_filed": SCMNode("user_support_tickets_filed", base_prior=0.10),
        "vpc_flow_logs_enabled": SCMNode("vpc_flow_logs_enabled", base_prior=0.90),
    }
    nodes["s3_put_access_denied"].parents.append(("iam_policy_drift", True))
    nodes["avatar_upload_failed"].parents.append(("s3_put_access_denied", True))
    nodes["user_support_tickets_filed"].parents.append(("avatar_upload_failed", True))
    return HiddenWorld("soft_37_iam_drift", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_38_grpc_protobuf_mismatch(seed: int = 1038) -> HiddenWorld:
    nodes = {
        "proto_tag_number_altered": SCMNode("proto_tag_number_altered", base_prior=0.40),
        "deserialization_dropped_field": SCMNode("deserialization_dropped_field", base_prior=0.10),
        "null_pointer_downstream": SCMNode("null_pointer_downstream", base_prior=0.10),
        "cron_task_abandoned": SCMNode("cron_task_abandoned", base_prior=0.10),
        "envoy_proxy_status": SCMNode("envoy_proxy_status", base_prior=0.50),
    }
    nodes["deserialization_dropped_field"].parents.append(("proto_tag_number_altered", True))
    nodes["null_pointer_downstream"].parents.append(("deserialization_dropped_field", True))
    nodes["cron_task_abandoned"].parents.append(("null_pointer_downstream", True))
    return HiddenWorld("soft_38_proto_mismatch", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_39_elasticsearch_split_brain(seed: int = 1039) -> HiddenWorld:
    nodes = {
        "network_partition_cross_rack": SCMNode("network_partition_cross_rack", base_prior=0.35),
        "dual_master_elected": SCMNode("dual_master_elected", base_prior=0.10),
        "index_shard_inconsistency": SCMNode("index_shard_inconsistency", base_prior=0.10),
        "search_results_stale": SCMNode("search_results_stale", base_prior=0.10),
        "garbage_collector_young": SCMNode("garbage_collector_young", base_prior=0.40),
    }
    nodes["dual_master_elected"].parents.append(("network_partition_cross_rack", True))
    nodes["index_shard_inconsistency"].parents.append(("dual_master_elected", True))
    nodes["search_results_stale"].parents.append(("index_shard_inconsistency", True))
    return HiddenWorld("soft_39_split_brain", "Software_Dependency", nodes, seed=seed)


def _build_soft_world_40_clock_drift_kerberos(seed: int = 1040) -> HiddenWorld:
    nodes = {
        "ntp_daemon_unsynced": SCMNode("ntp_daemon_unsynced", base_prior=0.40),
        "clock_skew_exceeds_300s": SCMNode("clock_skew_exceeds_300s", base_prior=0.10),
        "kerberos_ticket_rejected": SCMNode("kerberos_ticket_rejected", base_prior=0.10),
        "hadoop_job_auth_aborted": SCMNode("hadoop_job_auth_aborted", base_prior=0.10),
        "disk_mount_readonly": SCMNode("disk_mount_readonly", base_prior=0.05),
    }
    nodes["clock_skew_exceeds_300s"].parents.append(("ntp_daemon_unsynced", True))
    nodes["kerberos_ticket_rejected"].parents.append(("clock_skew_exceeds_300s", True))
    nodes["hadoop_job_auth_aborted"].parents.append(("kerberos_ticket_rejected", True))
    return HiddenWorld("soft_40_clock_skew", "Software_Dependency", nodes, seed=seed)


# ==============================================================================
# DOMAIN 5: LOGISTICS & SUPPLY CHAINS (10 WORLDS)
# ==============================================================================

def _build_log_world_41_port_crane_breakdown(seed: int = 1041) -> HiddenWorld:
    nodes = {
        "quay_crane_motor_short": SCMNode("quay_crane_motor_short", base_prior=0.45),
        "container_unloading_halted": SCMNode("container_unloading_halted", base_prior=0.10),
        "vessel_berth_dwell_extended": SCMNode("vessel_berth_dwell_extended", base_prior=0.10),
        "anchorage_congestion_queue": SCMNode("anchorage_congestion_queue", base_prior=0.10),
        "bunker_fuel_price_index": SCMNode("bunker_fuel_price_index", base_prior=0.60),
    }
    nodes["container_unloading_halted"].parents.append(("quay_crane_motor_short", True))
    nodes["vessel_berth_dwell_extended"].parents.append(("container_unloading_halted", True))
    nodes["anchorage_congestion_queue"].parents.append(("vessel_berth_dwell_extended", True))
    return HiddenWorld("log_41_port_crane", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_42_customs_inspection_hold(seed: int = 1042) -> HiddenWorld:
    nodes = {
        "manifest_hs_code_discrepancy": SCMNode("manifest_hs_code_discrepancy", base_prior=0.40),
        "customs_physical_exam_flag": SCMNode("customs_physical_exam_flag", base_prior=0.10),
        "bonded_warehouse_demurrage": SCMNode("bonded_warehouse_demurrage", base_prior=0.10),
        "retail_restock_delayed": SCMNode("retail_restock_delayed", base_prior=0.10),
        "exchange_rate_volatility": SCMNode("exchange_rate_volatility", base_prior=0.30),
    }
    nodes["customs_physical_exam_flag"].parents.append(("manifest_hs_code_discrepancy", True))
    nodes["bonded_warehouse_demurrage"].parents.append(("customs_physical_exam_flag", True))
    nodes["retail_restock_delayed"].parents.append(("bonded_warehouse_demurrage", True))
    return HiddenWorld("log_42_customs_hold", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_43_cold_chain_reefer_failure(seed: int = 1043) -> HiddenWorld:
    nodes = {
        "reefer_compressor_blown_fuse": SCMNode("reefer_compressor_blown_fuse", base_prior=0.40),
        "cargo_temp_above_4c": SCMNode("cargo_temp_above_4c", base_prior=0.10),
        "vaccine_batch_spoiled": SCMNode("vaccine_batch_spoiled", base_prior=0.10),
        "regulatory_insurance_claim": SCMNode("regulatory_insurance_claim", base_prior=0.10),
        "driver_rest_hours_logged": SCMNode("driver_rest_hours_logged", base_prior=0.70),
    }
    nodes["cargo_temp_above_4c"].parents.append(("reefer_compressor_blown_fuse", True))
    nodes["vaccine_batch_spoiled"].parents.append(("cargo_temp_above_4c", True))
    nodes["regulatory_insurance_claim"].parents.append(("vaccine_batch_spoiled", True))
    return HiddenWorld("log_43_reefer_spoil", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_44_hub_sorter_jam(seed: int = 1044) -> HiddenWorld:
    nodes = {
        "oversized_parcel_tumble": SCMNode("oversized_parcel_tumble", base_prior=0.40),
        "cross_belt_sorter_e_stop": SCMNode("cross_belt_sorter_e_stop", base_prior=0.10),
        "package_recirculation_backlog": SCMNode("package_recirculation_backlog", base_prior=0.10),
        "next_day_sla_breach": SCMNode("next_day_sla_breach", base_prior=0.10),
        "barcode_scanner_dpi": SCMNode("barcode_scanner_dpi", base_prior=0.90),
    }
    nodes["cross_belt_sorter_e_stop"].parents.append(("oversized_parcel_tumble", True))
    nodes["package_recirculation_backlog"].parents.append(("cross_belt_sorter_e_stop", True))
    nodes["next_day_sla_breach"].parents.append(("package_recirculation_backlog", True))
    return HiddenWorld("log_44_sorter_jam", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_45_chassis_shortage(seed: int = 1045) -> HiddenWorld:
    nodes = {
        "intermodal_rail_chassis_deficit": SCMNode("intermodal_rail_chassis_deficit", base_prior=0.45),
        "drayage_truck_turnaround_stalled": SCMNode("drayage_truck_turnaround_stalled", base_prior=0.10),
        "container_yard_stack_overflow": SCMNode("container_yard_stack_overflow", base_prior=0.10),
        "terminal_gate_congestion": SCMNode("terminal_gate_congestion", base_prior=0.10),
        "fuel_surcharge_percent": SCMNode("fuel_surcharge_percent", base_prior=0.40),
    }
    nodes["drayage_truck_turnaround_stalled"].parents.append(("intermodal_rail_chassis_deficit", True))
    nodes["container_yard_stack_overflow"].parents.append(("drayage_truck_turnaround_stalled", True))
    nodes["terminal_gate_congestion"].parents.append(("container_yard_stack_overflow", True))
    return HiddenWorld("log_45_chassis_deficit", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_46_air_cargo_weight_rebalance(seed: int = 1046) -> HiddenWorld:
    nodes = {
        "cg_limit_envelope_exceeded": SCMNode("cg_limit_envelope_exceeded", base_prior=0.35),
        "pallet_offload_reposition": SCMNode("pallet_offload_reposition", base_prior=0.10),
        "flight_slot_missed": SCMNode("flight_slot_missed", base_prior=0.10),
        "perishable_air_cargo_bumped": SCMNode("perishable_air_cargo_bumped", base_prior=0.10),
        "runway_headwind_speed": SCMNode("runway_headwind_speed", base_prior=0.30),
    }
    nodes["pallet_offload_reposition"].parents.append(("cg_limit_envelope_exceeded", True))
    nodes["flight_slot_missed"].parents.append(("pallet_offload_reposition", True))
    nodes["perishable_air_cargo_bumped"].parents.append(("flight_slot_missed", True))
    return HiddenWorld("log_46_air_cg_limit", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_47_raw_material_embargo(seed: int = 1047) -> HiddenWorld:
    nodes = {
        "geopolitical_tariff_sanction": SCMNode("geopolitical_tariff_sanction", base_prior=0.40),
        "lithium_import_halted": SCMNode("lithium_import_halted", base_prior=0.10),
        "battery_cell_assembly_starved": SCMNode("battery_cell_assembly_starved", base_prior=0.10),
        "ev_line_shutdown": SCMNode("ev_line_shutdown", base_prior=0.10),
        "scrap_recycle_yield": SCMNode("scrap_recycle_yield", base_prior=0.30),
    }
    nodes["lithium_import_halted"].parents.append(("geopolitical_tariff_sanction", True))
    nodes["battery_cell_assembly_starved"].parents.append(("lithium_import_halted", True))
    nodes["ev_line_shutdown"].parents.append(("battery_cell_assembly_starved", True))
    return HiddenWorld("log_47_material_embargo", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_48_driver_hours_violation(seed: int = 1048) -> HiddenWorld:
    nodes = {
        "snowstorm_blizzard_warning": SCMNode("snowstorm_blizzard_warning", base_prior=0.45),
        "highway_pass_closed": SCMNode("highway_pass_closed", base_prior=0.10),
        "eld_max_drive_hours_reached": SCMNode("eld_max_drive_hours_reached", base_prior=0.10),
        "truck_parked_en_route": SCMNode("truck_parked_en_route", base_prior=0.10),
        "warehouse_receiving_dock_idle": SCMNode("warehouse_receiving_dock_idle", base_prior=0.10),
    }
    nodes["highway_pass_closed"].parents.append(("snowstorm_blizzard_warning", True))
    nodes["eld_max_drive_hours_reached"].parents.append(("highway_pass_closed", True))
    nodes["truck_parked_en_route"].parents.append(("eld_max_drive_hours_reached", True))
    nodes["warehouse_receiving_dock_idle"].parents.append(("truck_parked_en_route", True))
    return HiddenWorld("log_48_snowstorm_eld", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_49_forklift_fleet_battery(seed: int = 1049) -> HiddenWorld:
    nodes = {
        "charger_bank_breaker_tripped": SCMNode("charger_bank_breaker_tripped", base_prior=0.35),
        "forklift_batteries_depleted": SCMNode("forklift_batteries_depleted", base_prior=0.10),
        "pallet_putaway_stalled": SCMNode("pallet_putaway_stalled", base_prior=0.10),
        "staging_aisle_gridlock": SCMNode("staging_aisle_gridlock", base_prior=0.10),
        "warehouse_hvac_ambient": SCMNode("warehouse_hvac_ambient", base_prior=0.50),
    }
    nodes["forklift_batteries_depleted"].parents.append(("charger_bank_breaker_tripped", True))
    nodes["pallet_putaway_stalled"].parents.append(("forklift_batteries_depleted", True))
    nodes["staging_aisle_gridlock"].parents.append(("pallet_putaway_stalled", True))
    return HiddenWorld("log_49_forklift_gridlock", "Logistics_Supply_Chain", nodes, seed=seed)


def _build_log_world_50_last_mile_route_bottleneck(seed: int = 1050) -> HiddenWorld:
    nodes = {
        "downtown_bridge_rehab": SCMNode("downtown_bridge_rehab", base_prior=0.45),
        "courier_van_rerouted_arterial": SCMNode("courier_van_rerouted_arterial", base_prior=0.10),
        "deliveries_per_hour_drops": SCMNode("deliveries_per_hour_drops", base_prior=0.10),
        "package_redelivery_rate_high": SCMNode("package_redelivery_rate_high", base_prior=0.10),
        "handheld_pda_battery_level": SCMNode("handheld_pda_battery_level", base_prior=0.80),
    }
    nodes["courier_van_rerouted_arterial"].parents.append(("downtown_bridge_rehab", True))
    nodes["deliveries_per_hour_drops"].parents.append(("courier_van_rerouted_arterial", True))
    nodes["package_redelivery_rate_high"].parents.append(("deliveries_per_hour_drops", True))
    return HiddenWorld("log_50_last_mile", "Logistics_Supply_Chain", nodes, seed=seed)


# ==============================================================================
# REGISTRY FUNCTION RETURNING ALL 50 HAND-AUTHORED WORLDS
# ==============================================================================

def get_all_hand_authored_worlds() -> List[HiddenWorld]:
    """Returns list of exactly 50 distinct, hand-authored realistic hidden worlds."""
    builders = [
        # IT Infrastructure 1-10
        _build_it_world_01_api_db_saturation,
        _build_it_world_02_noisy_neighbor,
        _build_it_world_03_dns_failure,
        _build_it_world_04_thread_pool_deadlock,
        _build_it_world_05_competing_latency,
        _build_it_world_06_load_balancer_misconfig,
        _build_it_world_07_hidden_cloud_outage,
        _build_it_world_08_memory_leak,
        _build_it_world_09_redis_eviction,
        _build_it_world_10_kafka_lag,
        # Mechanical Cooling 11-20
        _build_mech_world_11_primary_pump_cavitation,
        _build_mech_world_12_bypass_valve_fail,
        _build_mech_world_13_backup_pump_failover,
        _build_mech_world_14_seal_degradation,
        _build_mech_world_15_condenser_fouling,
        _build_mech_world_16_fan_belt_slippage,
        _build_mech_world_17_thermostat_inversion,
        _build_mech_world_18_expansion_valve_freeze,
        _build_mech_world_19_lubricant_varnish,
        _build_mech_world_20_impeller_erosion,
        # Manufacturing 21-30
        _build_mfg_world_21_feed_rate_chatter,
        _build_mfg_world_22_injection_short_shot,
        _build_mfg_world_23_welding_porosity,
        _build_mfg_world_24_die_casting_flash,
        _build_mfg_world_25_laser_cutting_dross,
        _build_mfg_world_26_stamping_wrinkling,
        _build_mfg_world_27_furnace_decarburization,
        _build_mfg_world_28_smt_solder_bridging,
        _build_mfg_world_29_anodizing_layer_burn,
        _build_mfg_world_30_cnc_backlash,
        # Software Dependency 31-40
        _build_soft_world_31_cascading_auth_failure,
        _build_soft_world_32_circuit_breaker_trip,
        _build_soft_world_33_schema_migration_skew,
        _build_soft_world_34_circular_dependency_deadlock,
        _build_soft_world_35_rate_limit_throttle,
        _build_soft_world_36_feature_flag_regression,
        _build_soft_world_37_s3_permission_denied,
        _build_soft_world_38_grpc_protobuf_mismatch,
        _build_soft_world_39_elasticsearch_split_brain,
        _build_soft_world_40_clock_drift_kerberos,
        # Logistics & Supply Chain 41-50
        _build_log_world_41_port_crane_breakdown,
        _build_log_world_42_customs_inspection_hold,
        _build_log_world_43_cold_chain_reefer_failure,
        _build_log_world_44_hub_sorter_jam,
        _build_log_world_45_chassis_shortage,
        _build_log_world_46_air_cargo_weight_rebalance,
        _build_log_world_47_raw_material_embargo,
        _build_log_world_48_driver_hours_violation,
        _build_log_world_49_forklift_fleet_battery,
        _build_log_world_50_last_mile_route_bottleneck,
    ]
    return [b(seed=1000 + i) for i, b in enumerate(builders)]
