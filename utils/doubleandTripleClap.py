import time
import sys
from timeit import main
# dcDectected=""
def detectdoubleclap():
   global dcDectected
   dcDectected=""
   global tcdetected
   tcdetected=""
   sys.path.append("..")
   from utils.clapDetector import ClapDetector, printDeviceInfo
   thresholdBias = 6000
   lowcut=200               #< increase this to make claps detection more strict 
   highcut=3200             #< decrease this to make claps detection more strict
   clapDetector = ClapDetector(inputDevice=-1, logLevel=10)
   clapDetector.initAudio()

   try:
      while True:
         audioData = clapDetector.getAudio()
         result = clapDetector.run(thresholdBias=thresholdBias, lowcut=lowcut, highcut=highcut, audioData=audioData)
         resultLength = len(result)    #< amount of claps detected (1 is single-clap, 2 is double-clap, etc)
         if resultLength == 2:
               print(f"Double clap detected! bias {thresholdBias}, lowcut {lowcut}, and highcut {highcut}")
               dcDectected = "Success"
               print(dcDectected)
               # clapDetector.saveAudio(folder="./")
               break
               return dcDectected
         elif resultLength == 3:
               print(f"Triple clap detected! bias {thresholdBias}, lowcut {lowcut}, and highcut {highcut}")
               tcdetected = "Success"
               print(tcdetected)
               # clapDetector.saveAudio(folder="./")
               break
               return tcdetected
         time.sleep(1/60)
         
   except KeyboardInterrupt:
      print("Exited gracefully")
   except Exception as e:
      print(f"error: {e}")
   finally:
      clapDetector.stop()
