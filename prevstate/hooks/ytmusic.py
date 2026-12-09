import subprocess
from time import sleep, time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import threading
import time
def launchsYoutubeMusic():
        start = ytmusic()
        ytmusicplaylist = "https://music.youtube.com/playlist?list=PL2JkVWjc3RwIe_sI4fXyUTPL9MYjpsZl_"
        start.getplaylist(ytmusicplaylist)
        start.shuffle()
class ytmusic:
    def __init__(self):
        chromePath = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        ytmusicprofile = r"Q:\projects\p2\tony\chromelocalhost\ytmusicchrome"
        command = [
                chromePath,
                "--remote-debugging-port=9222",
                f"--user-data-dir={ytmusicprofile}"
            ]
        subprocess.Popen(command)
        option = webdriver.ChromeOptions()
        option.add_experimental_option("debuggerAddress", "localhost:9222")
        global driver
        driver = webdriver.Chrome(options=option)

    def getplaylist(self,urlplay):
        self.urlplay=urlplay
        driver.get(urlplay)
        sleep(5)
    def shuffle(self):
        try:
            menu_locator = (By.CSS_SELECTOR, "ytmusic-menu-renderer button")
            WebDriverWait(driver, 10).until(EC.element_to_be_clickable(menu_locator))
            threedots = driver.find_element(*menu_locator)
            threedots.click()
            shuffle_locator = (By.XPATH, "//yt-formatted-string[text()='Shuffle play']")
            WebDriverWait(driver,3).until(EC.element_to_be_clickable(shuffle_locator))
            shufflebutton = driver.find_element(*shuffle_locator)
            shufflebutton.click()
            print("Successfully clicked Shuffle!")
        except Exception as e:
            print(f"An error occurred during shuffle: {e}")
start= ytmusic()
ytmusicplaylist = "https://music.youtube.com/playlist?list=PL2JkVWjc3RwIe_sI4fXyUTPL9MYjpsZl_"
start.getplaylist(ytmusicplaylist)
start.shuffle()

# (Include your ytmusic class and other imports here)

if __name__ == "__main__":
    music_thread = threading.Thread(target=launchsYoutubeMusic)
    music_thread.start()
    time.sleep(1)
    time.sleep(1)