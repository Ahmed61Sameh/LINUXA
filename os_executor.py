import os , subprocess  
from urllib.parse import quote





def find_app(target):
    target = target.lower()
    for folder in ["/usr/share/applications", "/var/lib/snapd/desktop/applications"]:
        if not os.path.exists(folder):
            continue
        for file in os.listdir(folder):
            if  not file.endswith(".desktop"):
                continue 
            name = file[:-8].lower()
            if target in name :
                full_path = os.path.join(folder , file)
                with open (full_path , "r") as x :
                    for line in x :
                        if line.startswith("Exec="):
                            exec_comm = line.replace("Exec=","").strip()
                            exec_comm = exec_comm.split("%")[0].strip()
                            return exec_comm



    return None



def find_folder_location(location_name):
    home = os.path.expanduser("~")
    folders={
    "home": "",
    "desktop": "Desktop",
    "documents": "Documents",
    "downloads": "Downloads",
    "videos": "Videos",
    "pictures": "Pictures",
    "music": "Music"
    }
    location_name = location_name.lower()
    if location_name in folders :
        path = os.path.join(home,folders[location_name])
        if os.path.isdir(path):
            return path

    return None



    
def find_path(name , kind):
    name = name.lower()
    home = os.path.expanduser("~")
    for root , dirs , files in os.walk(home):
        items = dirs if kind == "folder" else files
        for item in items :
            if name in item.lower():
                return os.path.join(root,item)

    return None 


def open_item(kind, name):
    try :
        if kind =="app" :
            comm = find_app(name)
            if comm is None :
                return {"status" : "error" , "message" : f"{name} not found"}
            subprocess.Popen(comm.split())

        elif kind == "folder" :
            path = find_folder_location(name) 
            if path is None :
                path = find_path(name ,"folder")
            if path is None :
                return {"status" : "error"   , "message" : f"folder {name} not found"}
            subprocess.Popen(["xdg-open" , path])

        elif kind == "file":
            path = find_path(name,"file")
            if path is None :
                return {"status" : "error" , "message" : f"file {name} not found"}
            subprocess.Popen(["xdg-open" , path])

        else :
            return {"status" : "error" , "message" : f"unknown type : {kind}"}
        return {"status" : "success" , "message" : f"{kind} {name} opened"} 

    except Exception as x :

        return {"status" : "error"   ,"message" : str(x)}



# c = open_item("app" , "firefox")
# print(c)            

# c = open_item("folder" , "kok")

# print(c)          

# c= open_item("file" , "z.txt")
# print(c)


def close_item(kind , name ):
    try :
        if kind == "app" :
            f = subprocess.run(["pkill" , name] , capture_output=True , text=True)
            return {"status" : "success" , "message" : f"App {name} closed"}



    except Exception as x :
        return {"status" : "error" , "message" : str(x)}

    
# c = close_item("app" , "firefox")
# print(c)


# c = close_item("folder" , "kok")

# print(c)          

    


def open_url(url):
    try :
        if not (url.startswith("http://") or url.startswith("https://")) :
            return {"status" : "error" , "message" : "invalid url"}
        subprocess.Popen(["xdg-open" , url])
        return {"status" : "success" , "message" : f"{url} opened"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


def google_search(text):
    return open_url("https://www.google.com/search?q=" + quote(text))

# c = google_search("facebook")
# print(c)


def lock_screen():
    try : 
        subprocess.run(["loginctl" , "lock-session"])
        return {"status" : "success" , "message" : "screen locked"}
    except Exception as x :
        return {"status"   : "error"    ,"message" : str(x)}

# c = lock_screen()
# print(c)





def restart_system():
    try :
        subprocess.run(["systemctl" , "reboot"])
        return {"status" : "success" , "message" : "restarting"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}



# c = restart_system()
# print(c)




def shutdown_system():
    try :
        subprocess.run(["systemctl" , "poweroff"])
        return {"status" : "success" , "message" : "shutting down"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


# c = shutdown_system()
# print(c)





def create_folder(name,locaation_name):
    try :
        location = find_folder_location(locaation_name)
        if location is None :
            return {"status" : "error"  ,   "message"  : "location not found"}
        path = os.path.join(location,name)
        os.mkdir(path)
        return {"status"   :  "success"   , "message"   :  f"folder {name} created in {location}"}
    except Exception as x :
        return {"status"   : "error"   , "message"   : str(x)}


# c = create_folder("lm","Videos")
# print(c)


def create_file(name,location_name):
    try : 
        folder = find_folder_location(location_name)
        if folder is None :
            folder = find_path(location_name,"folder")
        if folder is None :
            return {"status" :  "error" , "message"  : f"folder {location_name} not found"}
        path  = os.path.join(folder , os.path.basename(name))
        f = open(path , "x")
        f.close()
        return {"status"   :  "success"   , "message"   : f"file {name} created in {folder} "}    
    except FileExistsError :
        return {"status" : "error" , "message" : f"file {name} already exists"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}    


# c  =  create_file("ahmed" , "Music")
# print(c)    



def set_level(kind , level):
    try :
        level = int(level)

        if kind == "brightness" :
            level = max(1 , min(100 , level))
            f = subprocess.run(["sudo", "-n", "/usr/bin/brightnessctl", "set", f"{level}%"], capture_output=True, text=True)

        elif kind == "volume" :
            level = max(0 , min(100 , level))
            f = subprocess.run(["pactl" , "set-sink-volume" , "@DEFAULT_SINK@" , f"{level}%"] , capture_output=True , text=True)

        else :
            return {"status" : "error" , "message" : f"unknown type : {kind}"}

        if f.returncode != 0 :
            return {"status" : "error" , "message" : f"failed to set {kind} to {level}%"}

        return {"status" : "success" , "message" : f"{kind} set to {level}%"}

    except Exception as x :
        return {"status" : "error" , "message" : str(x)}



def mute_volume():
    try :
        check = subprocess.run(["pactl" , "get-sink-mute" , "@DEFAULT_SINK@"], capture_output=True, text=True)
        subprocess.run(["pactl" , "set-sink-mute" , "@DEFAULT_SINK@" , "toggle"])
        if "yes" in check.stdout :
            return {"status" : "success" , "message" : "volume unmuted"}
        else :
            return {"status" : "success" , "message" : "volume muted"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


# c = mute_volume()
# print(c)



def restart_app(target):
    try :
        close_item("app" , target)

        return open_item("app" , target)
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}



# c = restart_app("firefox")
# print(c) 


def find_file(name):
    h = os.path.expanduser("~")
    for root , dirs , files  in os.walk(h):
        if name in files :
            return os.path.join(root,name)

    return None


def rename_file(old_name,new_name):
    try :
        path = find_file(old_name)
        if path is None :
            return {"status"  : "error"   , "message"   :   f"file {old_name} not found"}

        path_1 = os.path.join(os.path.dirname(path),os.path.basename(new_name))
        if os.path.exists(path_1):
            return {"status" : "error" , "message" : f"{new_name} already exists"}

        os.rename(path,path_1)
        return {"status" : "success" , "message" : f"{old_name} renamed to {new_name}"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}

    
# c = rename_file("rizk", "ahmed")
# print(c)

        

def delete_file(name):
    try : 
        path = find_file(name)
        if path is None :
            return {"status"  :  "error"   ,  "message"  : f"file {name} not found"}
        subprocess.run(["gio"  , "trash"  ,path ] ,capture_output=True,text=True)

        return {"status" : "success" ,  "message" : f"file {name} moved to trash"}

    except Exception as x : 
        return {"status"  : "error"  , "message"  : str(x)}

# c = delete_file("shahin.txt")
# print(c)   


def find_folder(name):
    h   =os.path.expanduser("~")
    for root , dirs,files in os.walk(h):
        if name in dirs :
            return os.path.join(root , name )

    return None

def delete_folder(name) :
    try :
        if find_folder_location(name) is not None :
            return {"status" : "error" , "message" : f"{name} is a protected folder"}

        path = find_folder(name)
        if path is None :
            return {"status" : "error" , "message" : f"folder {name} not found"}

        subprocess.run(["gio" , "trash" , path] , capture_output=True , text=True)
        

        return {"status" : "success" , "message" : f"folder {name} moved to trash"}

    except Exception as x :
        return {"status" : "error" , "message" : str(x)}  


# c = delete_folder("lkl")
# print(c)

# ================= New functions =================

SHOW_WINDOW = True   # True = results also open in a separate window (False = return only)


def show_window(title , text):
    if not SHOW_WINDOW :
        return
    try :
        file_path = os.path.join("/tmp" , f"sound_os_{title}.txt")
        with open(file_path , "w") as f :
            f.write(text + "\n")
        subprocess.Popen(["xdg-open" , file_path])
    except Exception :
        pass


def list_files(location_name):
    try :
        path = find_folder_location(location_name)
        if path is None :
            path = find_path(location_name , "folder")
        if path is None :
            return {"status" : "error" , "message" : f"folder {location_name} not found"}

        if SHOW_WINDOW :
            try :
                subprocess.Popen(["xdg-open" , path])
            except Exception :
                pass

        items = sorted(os.listdir(path))
        if not items :
            return {"status" : "success" , "message" : f"{location_name} is empty"}

        text = ", ".join(items[:50])
        if len(items) > 50 :
            text += f" ... (+{len(items) - 50} more)"
        return {"status" : "success" , "message" : f"{len(items)} items in {location_name}: {text}"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


def show_processes():
    try :
        f = subprocess.run(["ps" , "-eo" , "pid,comm,%cpu,%mem" , "--sort=-%cpu"] , capture_output=True , text=True)
        if f.returncode != 0 :
            return {"status" : "error" , "message" : "could not read processes"}
        lines = f.stdout.strip().split("\n")[:11]
        text = "\n".join(lines)
        show_window("processes" , text)
        return {"status" : "success" , "message" : text}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


def show_usage(kind):
    try :
        msg = None

        if kind == "cpu" :
            f = subprocess.run(["vmstat" , "1" , "2"] , capture_output=True , text=True)
            lines = f.stdout.strip().split("\n")
            header = lines[1].split()
            values = lines[-1].split()
            idle = int(values[header.index("id")])
            msg = f"CPU usage: {100 - idle}%"

        elif kind == "ram" :
            f = subprocess.run(["free" , "-m"] , capture_output=True , text=True)
            for line in f.stdout.split("\n") :
                if line.startswith("Mem:") :
                    parts = line.split()
                    total = int(parts[1])
                    used = total - int(parts[6])
                    msg = f"RAM usage: {used} MB of {total} MB ({used * 100 // total}%)"

        elif kind == "disk" :
            f = subprocess.run(["df" , "-h" , "/"] , capture_output=True , text=True)
            parts = f.stdout.strip().split("\n")[1].split()
            msg = f"Disk usage: {parts[2]} used of {parts[1]} ({parts[4]}) , {parts[3]} free"

        else :
            return {"status" : "error" , "message" : f"unknown type : {kind}"}

        if f.returncode != 0 or msg is None :
            return {"status" : "error" , "message" : f"could not read {kind} usage"}

        show_window(kind , msg)
        return {"status" : "success" , "message" : msg}

    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


def rename_folder(old_name , new_name):
    try :
        if find_folder_location(old_name) is not None :
            return {"status" : "error" , "message" : f"{old_name} is a protected folder"}

        path = find_folder(old_name)
        if path is None :
            return {"status" : "error" , "message" : f"folder {old_name} not found"}

        path_1 = os.path.join(os.path.dirname(path) , os.path.basename(new_name))
        if os.path.exists(path_1) :
            return {"status" : "error" , "message" : f"{new_name} already exists"}

        os.rename(path , path_1)
        return {"status" : "success" , "message" : f"folder {old_name} renamed to {new_name}"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}


def show_date(kind):
    try :
        if kind == "date" :
            fmt = "+%A %d %B %Y"
        elif kind == "time" :
            fmt = "+%I:%M %p"
        elif kind == "datetime" :
            fmt = "+%A %d %B %Y , %I:%M %p"
        else :
            return {"status" : "error" , "message" : f"unknown type : {kind}"}

        f = subprocess.run(["date" , fmt] , capture_output=True , text=True)
        if f.returncode != 0 :
            return {"status" : "error" , "message" : "could not read the date"}
        return {"status" : "success" , "message" : f.stdout.strip()}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}
def show_battery():

    try:

        f = subprocess.run(
            ["acpi", "-b"],
            capture_output=True,
            text=True
        )

        if f.returncode != 0:
            return {
                "status": "error",
                "message": "could not read battery status"
            }

        text = f.stdout.strip()

        return {
            "status": "success",
            "message": text
        }

    except Exception as x:

        return {
            "status": "error",
            "message": str(x)
        }
def show_weather():

    try:

        f = subprocess.run(
            ["curl", "-s", "https://wttr.in/?format=3"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if f.returncode != 0:
            return {
                "status": "error",
                "message": "could not get weather"
            }

        weather = f.stdout.strip()

        if not weather:
            return {
                "status": "error",
                "message": "weather service returned no data"
            }

        return {
            "status": "success",
            "message": weather
        }

    except subprocess.TimeoutExpired:

        return {
            "status": "error",
            "message": "weather request timed out"
        }

    except Exception as x:

        return {
            "status": "error",
            "message": str(x)
        }
    


def set_connection(kind, state):
    try:
        if state not in ("on", "off"):
            return {"status": "error", "message": f"state must be on or off: {state}"}

        if kind == "wifi":
            f = subprocess.run(
                ["nmcli", "radio", "wifi", state],
                capture_output=True, text=True
            )
            ok = f.returncode == 0

        elif kind == "bluetooth":
            if state == "on":
                check = subprocess.run(
                    ["rfkill", "list", "bluetooth"],
                    capture_output=True, text=True
                )

                if check.returncode != 0:
                    return {"status": "error", "message": "could not check bluetooth block state"}

                if "Soft blocked: yes" in check.stdout:
                    unblock = subprocess.run(
                        ["sudo", "-n", "/usr/sbin/rfkill", "unblock", "bluetooth"],
                        capture_output=True, text=True, timeout=30
                    )

                    if unblock.returncode != 0:
                        return {
                            "status": "error",
                            "message": "could not unblock bluetooth. Authentication may have been cancelled."
                        }

            f = subprocess.run(
                ["bluetoothctl", "power", state],
                capture_output=True, text=True, timeout=15
            )

            check_power = subprocess.run(
                ["bluetoothctl", "show"],
                capture_output=True, text=True, timeout=10
            )

            output = check_power.stdout.lower()

            if state == "on":
                ok = "powered: yes" in output
            else:
                ok = "powered: no" in output
        elif kind == "airplane":
            f = subprocess.run(
                ["sudo", "-n","/usr/sbin/rfkill",
                "block" if state == "on" else "unblock","all"],
                capture_output=True,text=True
            )
            ok = f.returncode==0

        else:
            return {"status": "error", "message": f"unknown type: {kind}"}

        if not ok:
            return {"status": "error", "message": f"failed to turn {kind} {state}"}

        return {"status": "success", "message": f"{kind} turned {state}"}

    except Exception as x:
        return {"status": "error", "message": str(x)}



def show_connection(kind):
    try :
        if kind == "wifi" :
            f = subprocess.run(["nmcli" , "radio" , "wifi"] , capture_output=True , text=True)
            is_on = "enabled" in f.stdout

        elif kind == "bluetooth" :
            f = subprocess.run(["bluetoothctl" , "show"] , capture_output=True , text=True)
            is_on = "Powered: yes" in f.stdout

        elif kind == "airplane" :
            f = subprocess.run(["rfkill" , "list" , "all"] , capture_output=True , text=True)
            states = [line for line in f.stdout.split("\n") if "Soft blocked:" in line]
            is_on = len(states) > 0 and all("yes" in line for line in states)

        else :
            return {"status" : "error" , "message" : f"unknown type : {kind}"}

        if f.returncode != 0 :
            return {"status" : "error" , "message" : f"could not read {kind} state"}
        return {"status" : "success" , "message" : f"{kind} is {'on' if is_on else 'off'}"}

    except Exception as x :
        return {"status" : "error" , "message" : str(x)}
def handle_run_command(command):
    # only these Linux commands are allowed (read-only information commands)
    allowed = {"date" , "df" , "free" , "uptime" , "whoami" , "acpi"}
    try :
        parts = (command or "").split()
        if not parts or parts[0] not in allowed :
            return {"status" : "error" , "message" : "command not allowed"}

        r = subprocess.run(parts , capture_output=True , text=True , timeout=10)
        if r.returncode != 0 :
            return {"status" : "error" , "message" : (r.stderr or "").strip() or "command failed"}

        return {"status" : "success" , "message" : r.stdout.strip()}

    except subprocess.TimeoutExpired :
        return {"status" : "error" , "message" : "command timed out"}
    except Exception as x :
        return {"status" : "error" , "message" : str(x)}

# ================= Integration =================

def run_command(cmd):
    action = str(cmd.get("action") or "").lower()
    target = str(cmd.get("target") or "").lower()
    name = cmd.get("name")
    path = cmd.get("path") or cmd.get("location")
    url = cmd.get("url")
    value = cmd.get("value")

    if action == "open" :
        if url :
            return open_url(url)
        if not name :
            return {"status" : "error" , "message" : "name is required"}
        return open_item(target , name)

    if action == "close" :
        if not name :
            return {"status" : "error" , "message" : "name is required"}
        return close_item(target , name)

    if action == "search" :
        if not name :
            return {"status" : "error" , "message" : "name is required"}
        return google_search(name)

    if action == "lock" or action == "lock_screen" :
        return lock_screen()

    if action == "mute" :
        return mute_volume()

    if action == "shutdown" :
        return shutdown_system()

    if action == "restart" or action == "reboot" :
        if target == "system" :
            return restart_system()
        if target == "app" :
            if not name :
                return {"status" : "error" , "message" : "name is required"}
            return restart_app(name)
        return {"status" : "error" , "message" : "restart needs target system or app"}

    if action == "set" :
        if value is None :
            return {"status" : "error" , "message" : "value is required"}
        return set_level(target , value)

    if action == "create" :
        if not name or not path :
            return {"status" : "error" , "message" : "name and path (location) are required"}
        if target == "folder" :
            return create_folder(name , path)
        if target == "file" :
            return create_file(name , path)
        return {"status" : "error" , "message" : f"unknown type : {target}"}

    if action == "delete" or action == "remove" :
        if not name :
            return {"status" : "error" , "message" : "name is required"}
        if target == "folder" :
            return delete_folder(name)
        if target == "file" :
            return delete_file(name)
        return {"status" : "error" , "message" : f"unknown type : {target}"}

    if action == "rename" :
        if not name or not path :
            return {"status" : "error" , "message" : "name and path (new name) are required"}
        if target == "folder" :
            return rename_folder(name , path)
        if target == "file" :
            return rename_file(name , path)
        return {"status" : "error" , "message" : f"unknown type : {target}"}

    if action == "list" :
        if not name :
            return {"status" : "error" , "message" : "name (location) is required"}
        return list_files(name)

    if action == "enable" or action == "disable" :
        return set_connection(target , "on" if action == "enable" else "off")

    if action == "show":

        if target in ("date", "time", "datetime"):
            return show_date(target)

        if target == "battery":
            return show_battery()

        if target == "weather":
            return show_weather()

        if target in ("wifi", "bluetooth", "airplane"):
            return show_connection(target)

        if target == "processes":
            return show_processes()

        if target in ("cpu", "ram", "disk"):
            return show_usage(target)

        return {
            "status": "error",
            "message": f"unknown type : {target}"}

    if action == "run_command" :
        command_text = cmd.get("command") or name
        if not command_text :
            return {"status" : "error" , "message" : "command is required"}
        return handle_run_command(command_text)

    return {"status" : "error" , "message" : f"not supported: {action} {target}"}
def execute(command):
    try :
        result = run_command(command)
    except Exception as x :
        result = {"status" : "error" , "message" : str(x)}

    if not result :
        result = {"status" : "error" , "message" : "no result"}

    if result.get("status") == "success" :
        command["status"] = "success"
        command["message"] = result.get("message" , "")
    else :
        command["status"] = "failed"
        command["error"] = result.get("message" , "unknown error")
    return command
