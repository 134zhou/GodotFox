"""Wear Peach Tea and perform the fitting in the regular Godot window."""
import time
from client import SLOTS, running_player

if __name__=='__main__':
    with running_player() as (player,window):
        player.set_appearance("niangaohu")
        for slot in SLOTS:
            player.set_item(slot,'peach_tea')
        for i in range(21):
            player.set_pose(ParamHeadYaw=-.8*(1-i/20))
            time.sleep(.035)
        player.play_action('wave_right')
        time.sleep(2.2)
        player.play_action('shift_weight')
        time.sleep(3.3)
        player.play_action('knee_raise_right')
        window.wait()
