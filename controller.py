import time
import pydirectinput
from pynput import keyboard

# Configuração de segurança do pydirectinput
pydirectinput.FAILSAFE = False
pydirectinput.PAUSE = 0.01

class MacroController:
    def __init__(self, combo_sequence=None, delay_ms=100):
        self.combo_sequence = combo_sequence or ["z", "x", "c"]
        self.delay_ms = delay_ms / 1000.0
        self.is_executing = False
        self.last_execution_time = 0
        self.cooldown_s = 0.5  # Previne múltiplos triggers em rajada

    def update_config(self, combo_sequence=None, delay_ms=None):
        if combo_sequence is not None:
            self.combo_sequence = combo_sequence
        if delay_ms is not None:
            self.delay_ms = delay_ms / 1000.0

    def trigger_combo(self):
        """Executa a sequência de ataque configurada simulando DirectInput para o Roblox."""
        now = time.time()
        if self.is_executing or (now - self.last_execution_time < self.cooldown_s):
            return
        
        self.is_executing = True
        self.last_execution_time = now

        try:
            for key in self.combo_sequence:
                k = key.strip().lower()
                if k:
                    pydirectinput.keyDown(k)
                    time.sleep(0.03)
                    pydirectinput.keyUp(k)
                    time.sleep(self.delay_ms)
        finally:
            self.is_executing = False
