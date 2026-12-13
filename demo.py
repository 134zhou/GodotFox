from math import pi, sin
import sys
import time
from client import ROOT, running_player

if __name__=='__main__':
    with running_player() as (player,window):
        player.set_appearance("niangaohu")
        # Shift, turn to face the viewer, then let the cloth and tail settle.
        start=time.monotonic()
        while (elapsed:=time.monotonic()-start)<2.0:
            u=min(elapsed/.55,1)
            player.set_pose(ParamBodyShiftX=.9*u,ParamBodyLean=.72*u,
                            ParamHeadYaw=-.7*(1-u),ParamHeadRoll=-.24*u,
                            ParamBreath=.35+.18*sin(2*elapsed))
            time.sleep(.035)
        player.set_pose(ParamTailWag=.4)
        player.play_action('nod')
        player.set_pose(ParamMouthForm=.7)
        player.play_action('wave_right')
        start=time.monotonic()
        while (elapsed:=time.monotonic()-start)<2.1:
            player.set_pose(ParamMouthOpenY=.12+.70*sin(3*pi*elapsed)**2)
            time.sleep(.035)
        player.set_pose(ParamMouthOpenY=None,ParamMouthForm=None)
        if sys.argv[1:]:
            player.load_item(sys.argv[1])
        else:
            player.set_item('top','cocoa')
        player.set_item('sock_right','cocoa_long')
        player.play_action('knee_raise_right')
        time.sleep(1.15)
        player.set_item('bottom','cocoa')
        player.load_item_png('sock_right','cocoa_long',ROOT/'templates/sock_right.diamonds.png')
        time.sleep(1.1)
        player.set_pose(ParamBodyLean=None,ParamBodyShiftX=None,ParamHeadRoll=None,
                        ParamHeadYaw=None,ParamBreath=None)
        player.play_action('shift_weight')
        window.wait()
