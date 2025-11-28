from machine import Pin
import socket
import time
from machine import PWM
import socket
import os
import network
import math
import gc

#############Constantes###########################
PIN_LED = 2

PIN_A_R = 27
PIN_A_G = 14
PIN_A_B = 12

PIN_B_R = 4
PIN_B_G = 16
PIN_B_B = 17

PIN_C_R = 5
PIN_C_G = 18
PIN_C_B = 19

NUMPIX = 125 #Nombre de pixel de l'installation
#FACESSIZE=[8,6,4,3] #les faces et leur nombre de pixel par côté
#FACESSTART=[0,64,100,116] #Début de l'index de chaque face


CONFIG_FILE_NAME = 'pix.conf'

MINWAITTIME = 1/144 #sleep minimum à chaque itération de la boucle principale
# utilisé comme : max(MINWAITTIME, frametime - temps_éxécution_boule)
#Permet d'éviter les valeur négatives au cas ou le temps d'éxécution de la boucle dépasse frametime
#On veut en principe, toujours avoir un sleep de quelques ms dans une boucle infini. (En micropython c'est moins grave, mais sans ça on peut bricker les microcontroller)

#Mettre le client UDP en non bloquant ?

PORT = 441
IDMessage = 'METAPIXEL'

#Temps avant Timeout pendant la configuration
CONFWAIT = 10 #(quitte le mode configuration et retourne à la boucle prncipal
#si aucune commande n'est reçue dans le temps indiqué par la constante) 

MEMORYMONITOR = False #active les print de monitoring de la mémoire RAM
MONITORPRINTTIME = 5 #temps en seconde entre les prints de monitoring mémoire
acc = 0

#Couleurs
NOIR = [0,0,0]
GRIS = [128,128,128]
BLANC = [254,254,254]
ROUGE = [254,0,0]
BLEU = [0,0,254]
VERT = [0,254,0]
CONFMSG = b'\xff\xff\xff'

#############Initialisation PWM####################
LED = PWM(Pin(PIN_LED), freq=5000, duty_u16=32768)

AR = PWM(Pin(PIN_A_R), freq=5000, duty_u16=32768)
AG = PWM(Pin(PIN_A_G), freq=5000, duty_u16=32768) 
AB = PWM(Pin(PIN_A_B), freq=5000, duty_u16=32768)
PixA = [AR,AG,AB]

BR = PWM(Pin(PIN_B_R), freq=5000, duty_u16=32768)
BG = PWM(Pin(PIN_B_G), freq=5000, duty_u16=32768) 
BB = PWM(Pin(PIN_B_B), freq=5000, duty_u16=32768)
PixB = [BR,BG,BB]

CR = PWM(Pin(PIN_C_R), freq=5000, duty_u16=32768)
CG = PWM(Pin(PIN_C_G), freq=5000, duty_u16=32768) 
CB = PWM(Pin(PIN_C_B), freq=5000, duty_u16=32768) 
PixC = [CR,CG,CB]

Pixs = [PixA,PixB,PixC]


################Variables globales###########################
#Identifiants réseau
ssid = 'PixelsAP'
WPA = '59bc175ZQv357'
#ssid = 'Bbox-3E53B06F'
#WPA = 'mfwmJ9xYPbyMg5d24z'
#Autres variables réseau
IP = ''

client = False
server = False
configuring = False
configurateur = None

#Variables de fonctionnement électrnoique
valeurs = [[0,0,0],[0,0,0],[0,0,0]] #sur 8 bits
coord = [1,2] #Coordonnées des pixels du meta pix
frameTime = 1/24 #fréquence de rafraichissement du pixel
luminosite = [0,254] #Minimum et maximum de luminsoité
gamma = 2.2 #Gamma appliqué (1 = pas de Gamma, 2.2 est une valeur standard)

running = True


#########Initialisation du fichier de configuration #########


def creerConf(path) :
    nfile = open(path,'w')
    nfile.write('coord = 1,2,3\nframetime = 1/24')
    nfile.close()

def readConf(path) :
    try :
        file = open(path,'r')
    except :
        print('Aucun ficher de configuration trouvé, création du fichier ...')
        creerConf(path)
        file = open(path,'r')

    content = file.read()
    file.close()
    return content


def splitLigne(ligne) : #retourne le mot et la valeur dans une tableau si la ligne est de forme "mot = valeur", sinon retourne None
    motV = None #T'es motV Jack
    motV = [x.replace(' ','') for x in ligne.split('=') if x] #terrifiant one-liner
    if len(motV) == 2 :
        return motV
    else :
        print('Format non valide')
        return None

def chercherMotConf(mot) : #Renvois la première ligne où occure mot dans le fichier de config
    global CONFIG_FILE_NAME
    
    config = [x for x in readConf(CONFIG_FILE_NAME).split('\n') if x]
    for i in range(len(config)):
        if config[i].find(mot) >= 0 :
            return i
    return len(config)

def ecrireLigneConf(ligne,nligne) : #Ecrit la chaine de charactère ligne à la ligne numéro nligne dans le fichier de configuration (écrase si existente)
    global CONFIG_FILE_NAME
      
    config = readConf(CONFIG_FILE_NAME).split('\n')
    if nligne >= len(config) : #Rajout de ligne vides si besoin
        for i in range(nligne-len(config)+1) :
            config.append('')
    config[nligne] = ligne
    nconf = ''
    for l in config :
        nconf += l+'\n'
    #ouverture et écriture du fichier
    conf = open(CONFIG_FILE_NAME,'w')
    conf.write(nconf)
    conf.close()

def loadConf() : #Charge la configuration depuis le fichier de configuration
    global coord
    global frameTime
    global luminosite
    global gamma
    global CONFIG_FILE_NAME
    
    config = [x for x in readConf(CONFIG_FILE_NAME).split('\n') if x]
    
    for l in config :
        m,v = splitLigne(l)
        if m =='coord':
            coord =[int(c) for c in v.split(',') if c] #ça taquine le pythonique ou pas ???
        elif m =='frametime':
            v = v.split('/')
            if len(v)>1 :
                frameTime = float(v[0])/float(v[1])
            else :
                frameTime = float(v)
        elif m =='luminosite':
            luminosite = [int(x) for x in v.split(',') if x]
        elif m =='gamma' :
            gamma = float(v)

    print('Configuration chargée :\ncoord = ', coord,
          '\nframetime = ', frameTime,
          '\nluminosite = ',luminosite,
          '\ngamma = ',gamma)

loadConf()



############################## Jeu de Fonctions de fonctionnement ##################################
def allumerLED(v,ratio = 255) :
    global LED
    
    LED.duty_u16(int(v/ratio*65535))

def blinkLED(n,t=.1,v=255) :
    for b in range(n) :
            allumerLED(0)
            time.sleep(t)
            allumerLED(255)
            time.sleep(t)

def appliquerGamma(v) : #Attend et retourne un float représentant la valeur normalisée
    global gamma
    v = math.pow(v,gamma)
    return v
    
    
def appliquerLuminosite(v) : #Attend et retourne un float représentant la valeur normalisée
    global luminosite
    v = (luminosite[0]/255)+v*((luminosite[1]-luminosite[0])/255)
    return v

def allumerPixs(altV = None) :
    global Pixs
    global valeurs
    
    moyenne = 0
    for i in range(len(coord)) :
        for j in range(3) :
            if altV :
                v = altV[i][j]/254
            else :
                v = valeurs[i][j]/254 #La valeur 255 est réservée pour le mode configuration
            v = appliquerGamma(v)
            v = appliquerLuminosite(v)
            v = int(v*65535)
            moyenne += v
            Pixs[i][j].duty_u16(v)
    
    moyenne = moyenne/(3*len(coord))
    allumerLED(moyenne,65535)


def do_connect(): #Fonction de connexion au Wifi
    wlan = network.WLAN(network.WLAN.IF_STA)
    wlan.active(True)
    if not wlan.isconnected():
        print('connecting to network...')
        wlan.connect(ssid, WPA)
        drap = False
        while not wlan.isconnected():
            if drap :
                allumerLED(0)
                drap = False
            else :
                allumerLED(3,10)
    print('Connexion établie : ', wlan.ipconfig('addr4'))
    allumerLED(10,10)
    time.sleep(1)


################################# Jeu de Fonctions de configuration ##########################################
def blinkPixs(ipix, n=5, t=.2) :
    print('Blinking ',ipix)
    try :
        ipix = int(ipix)
    except :
        ipix = [0,1,2]
    else :
        ipix = [ipix]
    
    frame = [NOIR,NOIR,NOIR]
    for i in ipix :
        frame[i] = BLANC
    
    for j in range(n*2) :
        if j%2 == 0 :
            allumerPixs(frame)
        else :
            allumerPixs([NOIR,NOIR,NOIR])
        time.sleep(t)
    

def set_coord(ncoord) : #Ameliorer la verification de la validité des coordonnées.
    global NUMPIX
    
    pixl,ncoord = [int(x) for x in ncoord.split(' ') if x]
    confString = config = readConf(CONFIG_FILE_NAME).split('\n')[chercherMotConf('coord')]
    confString,_coords = confString.split('=')
    _coord = _coords.split(',')
    _coord[pixl]=str(ncoord)
    confString = 'coord='
    for i in range(3) :
        confString+=_coord[i]
        if i <2:
            confString +=','
        
    ecrireLigneConf(confString,chercherMotConf('coord')) #Ecriture de la ligne de configuration
    print('Coordonnée changée ',confString)
    return True


def set_frameTime(nframeTime) :
    global MINWAITTIME
    
    confString = 'frametime='
    nvframeTime = nframeTime
    print(nframeTime)
    try : #Tentative de lecture comme float
        nvframeTime = float(nvframeTime)
    except : 
        nvframeTime = nvframeTime.split('/')
        try : #Tentative de lecture comme fraction
            nvframeTime = int(nvframeTime[0])/int(nvframeTime[1])
        except :
            print('Fraction non valide')
            return False
    if nvframeTime > MINWAITTIME :
        confString+=nframeTime
        ecrireLigneConf(confString,chercherMotConf('frametime')) #Ecriture de la ligne de configuration
        print('Frametime set')
        return True
    else :
        print('Frametime non valide (attendu : float ou fraction)')
        return False


def set_luminosite(lmin_lmax) : #attend un str
    confString = 'luminosite='
    try :
        lmin_lmax = [max(0,min(255,int(x))) for x in lmin_lmax.split(' ')] #Clamp entre 0 et 255
    except :
        print("Format non valide (attendu : 'int,int')")
        return False
    else :
        confString += str(lmin_lmax[0])+','+str(lmin_lmax[1])
        ecrireLigneConf(confString,chercherMotConf('luminosite')) #Ecriture de la ligne de configuration
        return True

def set_gamma(ngamma): 
    confString = 'gamma='
    ngamma = ngamma
    try :
        ngamma = max(.1,min(3.,float(ngamma))) #Clamp entre 0.1 et 3.
    except :
        print("Format non valide (attendu : 'float')")
        return False
    else :
        confString += str(ngamma)
        ecrireLigneConf(confString,chercherMotConf('gamma')) #Ecriture de la ligne de configuration
        return True

def saveExit(a) :
    global configuring, configurateur
    global running
    global valeurs
    global server
    
    print('Fermeture du mode configuration...')
    loadConf()
    blinkLED(10,.1,255) #Feedback de changement de mode
    #ré-initialisation des variables
    configuring = False
    configurateur = None
    server.close()
    server = False
    running = True #Retour au mode affichage
    purgeUDPbuffer() #Purge du buffer UDP de tous les paquets obsolètes reçus mais non lu pendant la configuration
    print('Retour au mode affichage')

def coordtoPos(c):
    # Supprimer la logique par face pour avoir just un return de l'index de chaque pixel
    return str(c)

def list_conf(a) :
    global coord
    global luminosite
    global frameTime
    global gamma
    global configurateur
    
    loadConf() #Re-chargement de la configuration
    
    sc = ''
    for i in range(3) :
        try :
            coord[i]
        except :
            sc+='Coordonnées du pixel '+str(i)+'non assignée\n'
        else :
            sc+= 'Coordonnées du pixel '+str(i)+' : '+coordtoPos(coord[i])+'\n'
    sc += 'Framtime :\t'+str(frameTime)+' ('+str(1/frameTime)+'FPS)\n'
    sc += 'Gamma :\t'+str(gamma)+'\n'
    sc += 'Luminosite :\t' + str(luminosite[0]) + ',' + str(luminosite[1]) + '\n' #add lumin
    
    if configurateur is not None :
        print('envoi de : ',sc)
        configurateur.send(bytes(sc,'utf-8'))


#Initialisation du du dictionnaire des commandes de configuration
dicoCommande = {'b':blinkPixs, #ex message : b 1
                'l':set_luminosite, # l 3 248
                'f':set_frameTime, # f 1/24
                'g':set_gamma, # g 2.2
                'c':set_coord, # c 0 1 41
                'e':saveExit, # e
                'i':list_conf}# i
                #

############### Animations #####################

def onBoardBlinkDemarrage() :
    global allumerLED
    global blinkLED
    for i in range(255) :
        allumerLED(i)
        time.sleep(2/255)
        if i == 254 :
            blinkLED(5)

def pixsBlinkConnexion() :
    global allumerPixs
    global ROUGE, VERT, BLEU, NOIR, BLANC
    
    for i in range(12) :
        frames = [ROUGE,VERT,BLEU]
        allumerPixs([frames[i%3],frames[(i+1)%3],frames[(i+2)%3]])
        time.sleep(1/12)
    allumerPixs([BLANC,BLANC,BLANC])
    time.sleep(.2)
    
############### Initialisation réseau ##################
do_connect()

def startUDPclient() : #Initialisation du client UDP nécessaire au mode affichage
    global client
    client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) # UDP
    client.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1) # Enable broadcasting mode
    client.settimeout(frameTime*2/3)
    client.bind(("", 37020))
    print('UDP running')

def purgeUDPbuffer() :
    global client
    print('Purge du Buffer UDP')
    empty = False
    while not empty :
        try :
            client.recvfrom(NUMPIX*3)
        except OSError :
            empty = True

def startTCPserver() : #Fonction d'initalisation du server TCP nécessaire au mode configuration
    global server
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((IP,PORT))
    #server.settimeout(10*60)  # time in seconds
    server.listen(5)
    print('TCP running')

startUDPclient()

#############Boucle principale##########################
while True:
    start = time.time_ns()
    gc.collect() #Garbage collection (à voir les comparatifs avec et sans)
    
    ##################Mode Affichage###################
    if running :
        allumerLED(0)
        try :
            data, addr = client.recvfrom(NUMPIX*3) #Reception des données Timeout marche pour l'UDP !!! raise OSError        
            #print('data : ',data)
            if len(data)>max(coord*3) : #Traitement   !!!!!! Nettoyable/simplifiable
                for i in range(len(coord)):
                    if data[coord[i]] != None :
                        #print(data[coord[i]])
                        valeurs[i] = data[coord[i]*3:coord[i]*3+3]
                        #print('Valeurs : ',valeurs)
                        
            else :
                print('Coordonnées out of range !')
            #__________Si message d'activation de la configuration _______ #Pour le moment, le client UDP n'est jamais fermé, à voir si ça pose problème
            if valeurs.count(CONFMSG) :
                running = False
                valeurs = [NOIR,NOIR,NOIR]
                #Feedback de changement de mode
                print('Mode configuration activé')
                blinkLED(10,.1,255) 
                allumerPixs([NOIR,NOIR,NOIR])
                #Initialisation du server TCP
                startTCPserver()
                
            else :
                allumerPixs() #Rafraichissement de l'état des pixels en fonctions des données reçues
        
        except OSError :
            #print('No Data')
            pass
    ####################Mode Configuration#####################
    else : 
        if configuring : #______Boucle de configuration______________ !!! AJOUTER TIMER puisque settimeout n'est pas implémenté pour les ESP32 WROOM
            allumerPixs([GRIS,GRIS,GRIS])
            
            msgr = configurateur.recv(10) #reception et
            try :
                msg = [x for x in str(msgr,'utf-8').split(' ',1) if x] # Conversion en tableau de string string pour traitement
                #print(msg)
            except : #Si aucune commande reçue au bout de WAITCONF secondes
                print('Erreur dans la commande')
                pass
                
            if len(msg) == 2 : #Si commande effectivement reçue et conforme
                commande,arg = msg
                #print(commande,arg)
                #try :
                dicoCommande[commande](arg)
                #except :
                    #print('Commande non reconnue')
                    #print(dicoCommande)
                    
        
        else : #_________Boucle d'attente de connexion________________
            configurateur,b = server.accept() #Attente de connexion ... (pas de timeout, à voir si il en faudrait un)
            print(configurateur,b)
            print('sending id message...')
            configurateur.send(IDMessage) #Envoie du message d'identification (pour signifier qu'il s'agit bien d'un metapixel)
            
            intentions = configurateur.recv(4) #Reception des intentions du configurateur
            if intentions == b'SCAN' :
                pass
            elif intentions == b'CONF' :
                configuring = True
                server.settimeout(CONFWAIT) #Non implémentée dans cette distrib de micropython :(((((( ou en tout cas ça ne marche pas
                
                pixsBlinkConnexion()#Petite animation sympas pour comme feedback de connexion
        
    ######################Régulation du frametime##############   
    end = time.time_ns()
    wait = max(MINWAITTIME,frameTime - (end-start)/1000000000)
    time.sleep(wait)
    
    #Monitoring mémoire si activé
    if MEMORYMONITOR :
        acc += (end-start)/1000000000
        if acc > MONITORPRINTTIME :
            acc = 0
            print('Mémoire allouée : ',gc.mem_alloc(),' bytes\n',
                  'Mémoire libre : ',gc.mem_free(),' bytes\n',
                  'Utilisation mémoire : ',gc.mem_alloc()/(gc.mem_alloc()+gc.mem_free()),' %')

