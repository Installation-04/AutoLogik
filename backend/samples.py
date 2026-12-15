"""Programmes d'exemple (écrits à la main, sans IA) pour démarrer et tester l'export."""

SAMPLES = [
    {"name": "Moteur - démarrage/arrêt", "vendor": "rockwell",
     "description": "Auto-maintien avec arrêt NF, délai de démarrage de 3 s et voyant.",
     "content": {
         "tags": [
             {"name": "PB_Start", "data_type": "BOOL", "description": "Bouton-poussoir de démarrage (NO)"},
             {"name": "PB_Stop", "data_type": "BOOL", "description": "Bouton d'arrêt (NF, vrai = non appuyé)"},
             {"name": "Run_Req", "data_type": "BOOL", "description": "Demande de marche (auto-maintien)"},
             {"name": "Motor_Run", "data_type": "BOOL", "description": "Commande contacteur moteur"},
             {"name": "Start_Delay", "data_type": "TIMER", "description": "Délai avant démarrage", "initial": "3000"},
             {"name": "Lamp_Run", "data_type": "BOOL", "description": "Voyant moteur en marche"}],
         "routines": [{"name": "MainRoutine", "language": "RLL", "is_main": True, "description": "Logique principale",
                       "code": "// Demande de marche avec auto-maintien (PB_Stop est normalement fermé)\n[XIC(PB_Start),XIC(Run_Req)]XIC(PB_Stop)OTE(Run_Req);\n// Délai de 3 s avant démarrage\nXIC(Run_Req)TON(Start_Delay,?,?);\n// Commande moteur après le délai\nXIC(Start_Delay.DN)OTE(Motor_Run);\nXIC(Motor_Run)OTE(Lamp_Run);"}]}},
    {"name": "Réservoir - niveau", "vendor": "rockwell",
     "description": "Régulation tout-ou-rien du niveau avec hystérésis (texte structuré).",
     "content": {
         "tags": [
             {"name": "Level_PV", "data_type": "REAL", "description": "Niveau mesuré (%)"},
             {"name": "Level_Low", "data_type": "REAL", "description": "Seuil de démarrage pompe (%)", "initial": "30"},
             {"name": "Level_High", "data_type": "REAL", "description": "Seuil d'arrêt pompe (%)", "initial": "80"},
             {"name": "Pump_Cmd", "data_type": "BOOL", "description": "Commande de la pompe de remplissage"},
             {"name": "Fault_Sensor", "data_type": "BOOL", "description": "Défaut capteur (hors plage)"}],
         "routines": [{"name": "MainRoutine", "language": "ST", "is_main": True, "description": "Hystérésis niveau",
                       "code": "Fault_Sensor := (Level_PV < 0.0) OR (Level_PV > 100.0);\nIF Fault_Sensor THEN\n    Pump_Cmd := FALSE;\nELSIF Level_PV <= Level_Low THEN\n    Pump_Cmd := TRUE;\nELSIF Level_PV >= Level_High THEN\n    Pump_Cmd := FALSE;\nEND_IF;"}]}},
    {"name": "Convoyeur (SCL)", "vendor": "siemens",
     "description": "Convoyeur avec délai de redémarrage, en SCL.",
     "content": {
         "tags": [
             {"name": "Start", "data_type": "Bool", "direction": "input", "description": "Demande de marche"},
             {"name": "EStop_OK", "data_type": "Bool", "direction": "input", "description": "Arrêt d'urgence OK (vrai = pas d'arrêt)"},
             {"name": "Motor", "data_type": "Bool", "direction": "output", "description": "Contacteur convoyeur"},
             {"name": "Restart_Timer", "data_type": "TON", "description": "Temporisation de redémarrage"}],
         "routines": [{"name": "Main", "language": "ST", "is_main": True,
                       "code": "Restart_Timer(IN := NOT Motor AND Start, PT := T#2s);\nMotor := EStop_OK AND Start AND (Motor OR Restart_Timer.Q);"}]}},
    {"name": "Pompe (Machine Expert)", "vendor": "schneider",
     "description": "Commande de pompe avec marche/arrêt et défaut, texte structuré.",
     "content": {
         "tags": [
             {"name": "Pump_Request", "data_type": "BOOL", "direction": "input", "address": "%IX0.0", "description": "Demande de marche"},
             {"name": "Overload_OK", "data_type": "BOOL", "direction": "input", "address": "%IX0.1", "description": "Relais thermique OK"},
             {"name": "Pump_Run", "data_type": "BOOL", "direction": "output", "address": "%QX0.0", "description": "Contacteur pompe"}],
         "routines": [{"name": "PLC_PRG", "language": "ST", "is_main": True, "code": "Pump_Run := Pump_Request AND Overload_OK;"}]}},
]
