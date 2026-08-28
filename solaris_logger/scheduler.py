#!/usr/bin/env python
# scheduler.py — Entry point for Windows Task Scheduler
# Usage: python scheduler.py --mode 1min|15min|daily
# 
# For each mode:
#   1min: Subscribe to MQTT for 30s, write_1min(), write_state_changes()
#   15min: Subscribe to MQTT for 30s, write_15min()
#   daily: Subscribe to MQTT for 30s, write_daily()

import argparse
import logging
import sys
import time
from threading import Event

from solaris_logger.cache import TelemetryCache
from solaris_logger.mqtt_broker import MQTTBroker
from solaris_logger.db_writer import DBWriter

# Configure logging (writes to console + optional file)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)


def calculate_load_power(cache):
    """
    Calculate house consumption from energy balance:
    House Load = PV Power + Battery Discharge - Grid Export
    
    Args:
        cache: TelemetryCache instance
    
    Updates cache with calculated load_power if not already present.
    """
    pv_power = cache.get_value("pv_power", default=0)
    battery_power = cache.get_value("battery_power", default=0)
    grid_power = cache.get_value("grid_power", default=0)
    
    # Only calculate if load_power is 0 or missing
    existing_load = cache.get_value("load_power", default=0)
    if existing_load == 0 and (pv_power > 0 or battery_power > 0):
        # Energy balance: load = pv + battery_discharge - grid_export
        # battery_power positive = discharge, negative = charge
        # grid_power positive = export, negative = import
        calculated_load = pv_power + max(0, battery_power) - max(0, grid_power)
        calculated_load = max(0, calculated_load)  # Load can't be negative
        
        cache.update("load_power", calculated_load)
        logger.debug(f"Calculated load_power: {calculated_load:.1f}W (pv={pv_power:.1f}, batt={battery_power:.1f}, grid={grid_power:.1f})")


def run_scheduler(mode: str, mqtt_timeout: int = 30) -> int:
    """
    Run scheduled task.
    
    Args:
        mode: "1min", "15min", or "daily"
        mqtt_timeout: seconds to wait for MQTT data before giving up
    
    Returns:
        0 on success, 1 on error
    """
    try:
        # Initialize cache and MQTT broker
        cache = TelemetryCache()
        mqtt = MQTTBroker(cache)
        writer = DBWriter()
        
        logger.info(f"Starting {mode} task...")
        
        # Connect to MQTT and wait for data
        try:
            mqtt.start()
            logger.info(f"Waiting {mqtt_timeout}s for MQTT data...")
            time.sleep(mqtt_timeout)
            mqtt.stop()
        except Exception as mqtt_err:
            logger.warning(f"MQTT connection failed: {mqtt_err}. Proceeding with cached data.")
            # Continue anyway — cache may have data from previous run
        
        # Check cache freshness (default max age: 5 minutes)
        MAX_CACHE_AGE = 300  # seconds
        is_fresh, max_age, min_age, metrics_checked = cache.check_freshness(MAX_CACHE_AGE)
        
        if not is_fresh:
            msg = f"Cache stale: {max_age}s old (max {MAX_CACHE_AGE}s)"
            logger.warning(msg)
            writer.log_freshness("STALE", max_age=max_age, min_age=min_age, metrics_checked=metrics_checked, message=msg)
            logger.info(f"{mode} task skipped (stale data)")
            return 0
        
        # Cache is fresh - proceed with writes
        writer.log_freshness("FRESH", max_age=max_age, min_age=min_age, metrics_checked=metrics_checked, 
                           message=f"Cache fresh: {max_age}s old")
        
        # Write to database based on mode
        if mode == "1min":
            logger.info("Writing 1-minute summary...")
            calculate_load_power(cache)  # Calculate house consumption before writing
            writer.write_1min(cache)
            writer.write_state_changes(cache)
        
        elif mode == "15min":
            logger.info("Writing 15-minute summary...")
            calculate_load_power(cache)  # Calculate house consumption before writing
            writer.write_15min(cache)
        
        elif mode == "daily":
            logger.info("Writing daily summary...")
            writer.write_daily(cache)
        
        else:
            logger.error(f"Unknown mode: {mode}")
            return 1
        
        logger.info(f"{mode} task completed successfully")
        return 0
    
    except Exception as e:
        logger.error(f"Error in {mode} task: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Solaris scheduler entry point")
    parser.add_argument(
        "--mode",
        required=True,
        choices=["1min", "15min", "daily"],
        help="Scheduled task mode"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="MQTT connection timeout in seconds (default: 30)"
    )
    
    args = parser.parse_args()
    exit_code = run_scheduler(args.mode, args.timeout)
    sys.exit(exit_code)
