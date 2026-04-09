import os
import time
import threading
import utils.clapDetector as clapDetector 
import utils.ytmusic as ytm
import utils.doubleandTripleClap as dc
import subprocess
from pycaw.pycaw import AudioUtilities
import pyautogui

def WslOpenAndRunCommands():
    terminalpath = r"C:/Program Files/WindowsApps/Microsoft.WindowsTerminal_1.23.20211.0_x64__8wekyb3d8bbwe/wt.exe"
    subprocess.run(['wt.exe', 'powershell.exe', '-NoExit', '-Command', 'wsl'])
    time.sleep(2)
    pyautogui.typewrite('cd ~; on; fastfetch')
    pyautogui.press('enter')

def SetVolumePercentage(percent):
    percent = max(0.0, min(100.0, float(percent)))
    device = AudioUtilities.GetSpeakers()
    volume = device.EndpointVolume
    scalar_value = percent / 100.0
    volume.SetMasterVolumeLevelScalar(scalar_value, None)
    print(f"Volume set to {percent}%")

def launch_youtube_music():
    music_bot = ytm.ytmusic()
    ytmusicPlaylist = "https://music.youtube.com/playlist?list=PL2JkVWjc3RwIe_sI4fXyUTPL9MYjpsZl_"
    music_bot.getplaylist(ytmusicPlaylist)
    music_bot.shuffle()

ChromePath = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
TerminalPath = r"C:/Program Files/WindowsApps/Microsoft.WindowsTerminal_1.23.20211.0_x64__8wekyb3d8bbwe/wt.exe"
vscode = r"E:\softwares\Microsoft VS Code"
ironmanthemebuturl="https://youtu.be/UvnWxN5bK68?si=qI3Jz3PGqvYkGfMW&t=4"
ironmanthemebutaudio=r"Q:\projects\p2\tony\IronMan2audio.mp3"
yt = "https://www.youtube.com/" 
animepahe = "https://www.animepahe.pw/" 
myanimelist = "https://myanimelist.net/animelist/NotVarad" 

# print(clapDetector.printDeviceInfo())  # device is 6
clapDetector.ClapDetector(inputDevice=6) # so puting 6 hehe
dc.detectdoubleclap()
if dc.dcDectected == "Success":
    SetVolumePercentage(70)
    os.startfile(ironmanthemebutaudio)
    time.sleep(3)
    music_thread = threading.Thread(target=launch_youtube_music)
    music_thread.start()
    subprocess.Popen([ChromePath, myanimelist, "--new-window"])
    subprocess.Popen([ChromePath, animepahe, "--new-tab"])
    subprocess.Popen([ChromePath, yt, "--new-tab"])
    WslOpenAndRunCommands()
    
elif dc.tcdetected == "Success":
    SetVolumePercentage(70)
    subprocess.Popen([ChromePath, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "--new-window"])

'''
chrome_path = "C:/Program Files/Google/Chrome/Application/chrome.exe"
url = r"Q:\everything-sorted\music-video\Oshi no ko OP1 idol.mp4" # for opening a vid in browswer from internal file
url1 = "https://www.youtube.com/watch?v=dQw4w9WgXcQ" # for opening a vid in browswer from yt
subprocess.Popen([chrome_path, url, "--new-window"])
os.startfile(r"Q:\everything-sorted\all-the-music-folders-i-created\japanesev2\034 - Nyanpasu.mp3") # for opening an audio in vlc
'''
