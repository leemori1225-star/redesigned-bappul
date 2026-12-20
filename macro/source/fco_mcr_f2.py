import time
import pydirectinput
import fco_mcr_config as config

def f2_timer(push_active):
    while config.state.is_running :
        if config.state.is_active and push_active['use_f2'].get(): 

            pydirectinput.press("f2")
            time.sleep(15)