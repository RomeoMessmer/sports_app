import logging
import fastf1

logging.basicConfig(level=logging.INFO)
fastf1.set_log_level("INFO")

print("FastF1-Version:", fastf1.__version__)

session = fastf1.get_session(2026, "Bahrain", "Race")
print("Session:", session.event.EventName, session.name)
session.load(telemetry=False, laps=True, weather=False)

print("Anzahl Runden:", len(session.laps))