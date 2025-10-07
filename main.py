import hashlib, requests, time
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from config import *

PUSHBULLET_URL = "https://api.pushbullet.com/v2"

def send_note(title, body):
    data = {"type": "note", "title": title, "body": body}
    r = requests.post(
        f"{PUSHBULLET_URL}/pushes",
        headers={"Access-Token": PUSHBULLET_TOKEN},
        json=data,
        timeout=30
    )
    r.raise_for_status()
    return r.json()

def send_file(file_path, file_name=None, body=""):
    if file_name is None:
        file_name = file_path.split("/")[-1]

    r = requests.post(
        f"{PUSHBULLET_URL}/upload-request",
        headers={"Access-Token": PUSHBULLET_TOKEN},
        json={"file_name": file_name}
    )
    r.raise_for_status()
    upload_data = r.json()

    with open(file_path, "rb") as f:
        upload_resp = requests.post(upload_data["upload_url"], data=upload_data["data"], files={"file": f})
        upload_resp.raise_for_status()

    push_data = {
        "type": "file",
        "file_name": upload_data["file_name"],
        "file_url": upload_data["file_url"],
        "body": body
    }
    r = requests.post(
        f"{PUSHBULLET_URL}/pushes",
        headers={"Access-Token": PUSHBULLET_TOKEN},
        json=push_data
    )
    r.raise_for_status()
    return r.json()



lastCityMMNews = [""]
lastCityBIPChanges = []
lastCityZIMHashes = [""] * len(CITY_ZIM_LINKS)
lastCityZIMBIPChanges = []
lastCityZIMBIPChangesRegistry = []
BIPOnlyNewArticles = False

# def checkCityMM():
#     print("Checking CityMM")
#     global lastCityMMNews
    
#     # fetch and parse xml
#     r = requests.get(CITY_MM/feed, timeout=30)
#     if r.status_code != 200:
#         print(f"Error {r.status_code} while fetching MM", r.text)
#         send_note(f"Error {r.status_code} while fetching MM", r.text)
#         return
#     root = ET.fromstring(r.content)
    
#     # extract news
#     lastNews = []
#     for news in root.findall(".//item"):
#         title = news.find("title").text
#         link = news.find("link").text
#         pubDate = news.find("pubDate").text
#         desc = news.find("description").text
#         lastNews.append({"title": title, "link": link, "date": pubDate, "desc": desc})

#         # check for new news
#         if not any(item["link"] == link for item in lastCityMMNews):
#             print(f"New news on {CITY_NAME}MM! {title}")
#             send_note(title, f"{pubDate}\n{link}\n{desc[:150]}")
#     lastCityMMNews = lastNews
firstRun = True

def checkCityMM():
    print("Checking CityMM")
    global lastCityMMNews
    
    # fetch and parse xml
    r = requests.get(CITY_MM, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    if r.status_code != 200:
        print(f"Error {r.status_code} while fetching MM {r.text} \n{str(r.content)}", r.text)
        send_note(f"Error {r.status_code} while fetching MM", r.text)
        return
    
    current_hash = hashlib.sha256(r.text.encode("utf-8")).hexdigest()
    if current_hash == lastCityMMNews[0]:
        print("No changes detected on CityMM")
        return
    lastCityMMNews[0] = current_hash
    print("Changes detected on CityMM or was empty")
    

    # take screenshot
    if not firstRun:
        params = {"access_key": APIFLASH_TOKEN, "url": CITY_MM}
        response = requests.get("https://api.apiflash.com/v1/urltoimage", params=params, timeout=60)
        if response.status_code != 200:
            send_note("Content changed on {CITY_MM} but error during screenshot", response.text)
        else:
            with open("screenshot.jpeg", "wb") as file:
                file.write(response.content)

    # send notification
    print(f"New change on {CITY_MM}!")
    send_note(f"Update on {CITY_MM} detected", CITY_MM)
    send_file("screenshot.jpeg", file_name="screenshot.jpeg")


def checkCityBIP():
    print("Checking CityBIP")
    global lastCityBIPChanges

    # fetch and parse json
    r = requests.get(f"{CITY_BIP}api/contexts/default/registries?limit=40&offset=0&timeperiod=2", timeout=30)
    if r.status_code != 200:
        print(f"Error {r.status_code} while fetching BIP", r.text)
        send_note(f"Error {r.status_code} while fetching BIP", r.text)
        return
    data = r.json()

    # extract changes
    lastChanges = []
    for change in data["elements"]:
        if change["info"] == "Publikacja artykułu" or (not BIPOnlyNewArticles):
            title = change["article"]["title"]
            link = f"{CITY_BIP}{change['article']['link']}"
            pubDate = change["date"]
            desc = change["info"]
            lastChanges.append({"title": title, "link": link, "date": pubDate, "desc": desc})

            # check for new changes
            if not any(item["link"] == link for item in lastCityBIPChanges):
                print(f"New change on {CITY_NAME}BIP! {title}")
                send_note(title, f"{pubDate}\n{link}\n{desc[:150]}")
    lastCityBIPChanges = lastChanges

def checkCityZIM():
    print("Checking CityZIM")
    global lastCityZIMHashes

    for i, link in enumerate(CITY_ZIM_LINKS):
        # fetch page and compute hash
        r = requests.get(link, timeout=30)
        if r.status_code != 200:
            print(f"Error {r.status_code} while fetching ZIM", r.text)
            send_note(f"Error {r.status_code} while fetching ZIM", r.text)
            continue
        current_hash = hashlib.sha256(r.text.encode("utf-8")).hexdigest()

        # check for changes
        if lastCityZIMHashes[i] == "":
            lastCityZIMHashes[i] = current_hash
            continue
        elif current_hash == lastCityZIMHashes[i]:
            continue
        lastCityZIMHashes[i] = current_hash

        # take screenshot
        params = {"access_key": APIFLASH_TOKEN, "url": f"{link}"}
        response = requests.get("https://api.apiflash.com/v1/urltoimage", params=params, timeout=60)
        if response.status_code != 200:
            send_note("Content changed but error during screenshot", response.text)
            continue
        with open("screenshot.jpeg", "wb") as file:
            file.write(response.content)

        # send notification
        print(f"New change on {CITY_NAME}ZIM! {link}")
        send_note("Update on ZIM", link)
        send_file("screenshot.jpeg", file_name="screenshot.jpeg")

def checkCityZIMBIP():
    print("Checking CityZIMBIP Ostatnio dodane lub zmodyfikowane artykuły")
    global lastCityZIMBIPChanges

    # fetch and parse html
    r = requests.get(f"{CITY_ZIM_BIP}ostatnie-modyfikacje.html", timeout=30)
    if r.status_code != 200:
        print(f"Error {r.status_code} while fetching ZIM BIP latest changes", r.text)
        print(f"Error {r.status_code} while fetching ZIM BIP latest changes", r.text)
        send_note(f"Error {r.status_code} while fetching ZIM BIP latest changes", r.text)
        return
    soup = BeautifulSoup(r.content, "html.parser")
    
    # extract changes
    lastChanges = []
    changes = soup.select(".s.effect1")
    for change in changes:
        title = change.select(".s2")[0].get_text()
        link = f"{CITY_ZIM_BIP}{change.select('a')[1].get('href')}"
        pubDate = change.select(".s.effect1 div.pull-left.nobcg span")[1].get_text()
        desc = change.select("p.s3")[0].get_text()
        lastChanges.append({"title": title, "link": link, "date": pubDate, "desc": desc})

        # check for new changes
        if not any(item["link"] == link for item in lastCityZIMBIPChanges):
            print(f"New change on {CITY_NAME}ZIMBIP! {title}")
            send_note(title, f"{pubDate}\n{link}\n{desc[:150]}")
    lastCityZIMBIPChanges = lastChanges

def checkCityZIMBIPRegistry():
    print("Checking CityZIMBIP Rejestr zmian strony BIP")
    global lastCityZIMBIPChangesRegistry

    # fetch and parse html
    r = requests.get(f"{CITY_ZIM_BIP}rejestr-zmian.html", timeout=30)
    if r.status_code != 200:
        print(f"Error {r.status_code} while fetching ZIM BIP changes registry", r.text)
        send_note(f"Error {r.status_code} while fetching ZIM BIP changes registry", r.text)
        return
    soup = BeautifulSoup(r.content, "html.parser")
    
    # extract changes
    lastChanges = []
    changes = soup.select(".s.effect1")
    for change in changes:
        title = change.select(".s2")[0].get_text()
        link = f"{CITY_ZIM_BIP}{change.select('a')[1].get('href')}"
        pubDate = change.select(".s.effect1 div.pull-left.nobcg span")[1].get_text()
        desc = change.select("p.s3")[0].get_text()
        lastChanges.append({"title": title, "link": link, "date": pubDate, "desc": desc})

        # check for new changes
        if not any(item["link"] == link for item in lastCityZIMBIPChangesRegistry):
            print(f"New change on {CITY_NAME}ZIMBIP! {title}")
            send_note(title, f"{pubDate}\n{link}\n{desc[:150]}")
    lastCityZIMBIPChangesRegistry = lastChanges

def main():
    while True:
        try:
            checkCityMM()
        except Exception as e:
            print(f"Error in checkCityMM: {e}")

        try:
            checkCityBIP()
        except Exception as e:
            print(f"Error in checkCityBIP: {e}")

        try:
            checkCityZIM()
        except Exception as e:
            print(f"Error in checkCityZIM: {e}")

        try:
            checkCityZIMBIP()
        except Exception as e:
            print(f"Error in checkCityZIMBIP: {e}")

        try:
            checkCityZIMBIPRegistry()
        except Exception as e:
            print(f"Error in checkCityZIMBIPRegistry: {e}")

        print("Checks completed. Waiting for 2 minutes before next cycle...")
        time.sleep(120)
        global firstRun
        firstRun = False

if __name__ == "__main__":
    main()
