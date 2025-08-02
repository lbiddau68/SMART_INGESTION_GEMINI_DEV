# authenticator_r3_2.py

import logging
import time
import sys
import pyotp
import subprocess
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.firefox import GeckoDriverManager
import os

# Configura logging per includere il nome del file e il numero di linea
logging.basicConfig(
    level=logging.INFO,  # Set logging level to INFO
    format='%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
)
logger = logging.getLogger(__name__)

# Soppressione dei log DEBUG da selenium e webdriver_manager
logging.getLogger('selenium').setLevel(logging.WARNING)
logging.getLogger('webdriver_manager').setLevel(logging.WARNING)

# Definisci le credenziali utilizzando variabili d'ambiente per la sicurezza
USERNAME_FIRST = os.getenv("GCP_USERNAME_FIRST", "37223463@gcloud.telecomitalia.it")
USERNAME_SECOND = os.getenv("GCP_USERNAME_SECOND", "37223463")
DOMAIN_PASSWORD = os.getenv("GCP_DOMAIN_PASSWORD", "Noslin$,2605")
OTP_SECRET_KEY_PATH = os.getenv("GCP_OTP_SECRET_KEY", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'otp_secret.txt'))

def load_secret_key(file_path=OTP_SECRET_KEY_PATH):
    """
    Carica la chiave segreta dal file.
    """
    try:
        with open(file_path, 'r') as f:
            secret_key = f.read().strip()
            logger.info("Chiave segreta caricata con successo.")
            return secret_key
    except FileNotFoundError:
        logger.error(f"File {file_path} non trovato. Fornire un file di chiave segreta valido.")
        return None
    except Exception as e:
        logger.error(f"Errore nel caricamento della chiave segreta: {str(e)}")
        return None

def generate_otp(secret_key):
    """
    Genera un OTP utilizzando la chiave segreta fornita.
    """
    try:
        totp = pyotp.TOTP(secret_key)
        otp = totp.now()
        logger.info(f"OTP generato: {otp}")
        return otp
    except Exception as e:
        logger.error(f"Errore nella generazione dell'OTP: {str(e)}")
        return None

def wait_for_element(driver, by, value, timeout=20):
    """Aspetta che un elemento sia cliccabile e lo ritorna."""
    try:
        element = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((by, value))
        )
        return element
    except Exception as e:
        logger.error(f"Elemento non trovato o non cliccabile: {value}")
        return None

def run_gcloud_auth():
    """
    Esegue il comando 'gcloud auth application-default login' e gestisce l'autenticazione tramite Selenium.
    """
    try:
        logger.info("Inizio esecuzione di 'gcloud auth application-default login' per configurare ADC.")
        
        # Avvia il processo gcloud
        process = subprocess.Popen(
            ['gcloud', 'auth', 'application-default', 'login'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # Unisce stderr a stdout
            text=True
        )
        
        logger.info("Processo 'gcloud' avviato correttamente.")
        
        url = None
        # Legge l'output del processo per estrarre l'URL usando regex
        logger.info("Inizio lettura dell'output del processo gcloud.")
        url_pattern = re.compile(r'https?://\S+')

        # Legge l'output riga per riga
        while True:
            line = process.stdout.readline()
            if not line:
                logger.warning("Fine dell'output del processo gcloud raggiunta senza trovare l'URL di autenticazione.")
                break
            line = line.strip()
            logger.debug(f"Output gcloud: {line}")
            print(line)  # Stampa l'output per l'utente

            # Cerca un URL nella linea
            match = url_pattern.search(line)
            if match:
                url = match.group(0)
                logger.info(f"URL di autenticazione estratto: {url}")
                break

        if url:
            print(f"\n Apri il seguente URL nel tuo browser per completare l'autenticazione:\n{url}\n")
            logger.info("URL di autenticazione fornito all'utente.")
            
            # Inizializza Selenium per aprire Firefox con l'URL estratto
            logger.info("Inizializzazione di Selenium per aprire Firefox con l'URL di autenticazione.")
            
            firefox_options = FirefoxOptions()
            firefox_options.binary_location = "/Applications/Firefox.app/Contents/MacOS/firefox" 
            firefox_options.add_argument("--new-window")
            # Puoi aggiungere altre opzioni se necessario, come headless mode
            # firefox_options.add_argument("--headless")

            service = FirefoxService(GeckoDriverManager().install())
            driver = webdriver.Firefox(service=service, options=firefox_options)
            
            try:
                # Automatizza l'autenticazione utilizzando Selenium
                logger.info("Avvio del processo di autenticazione automatizzata tramite authenticator_r3.")
                success = authenticate(driver, url)
                if not success:
                    logger.error("Autenticazione automatizzata tramite authenticator_r3 fallita.")
                    sys.exit(1)
                logger.info("Autenticazione automatizzata tramite authenticator_r3 completata con successo.")
                
                # Non è necessario inviare il codice di verifica a gcloud poiché l'autenticazione è completata
                logger.info("Autenticazione completata. Processo 'gcloud' dovrebbe terminare.")
            except Exception as e:
                logger.error("Errore durante l'autenticazione automatizzata tramite authenticator_r3.")
                logger.exception(e)
                sys.exit(1)
            finally:
                # Chiudi il driver Selenium
                driver.quit()
                logger.info("Driver Selenium chiuso correttamente dopo l'autenticazione.")
        
        else:
            logger.error("Non è stato possibile estrarre l'URL di autenticazione dall'output di gcloud.")
            stderr = process.stderr.read()
            if stderr:
                logger.error(f"Errore di gcloud: {stderr}")
            sys.exit(1)
        
        # Attende la terminazione del processo
        logger.info("Attesa della terminazione del processo gcloud.")
        process.wait()
        
        if process.returncode != 0:
            logger.error("gcloud auth application-default login è fallito.")
            # Legge l'errore se presente
            stderr = process.stderr.read()
            if stderr:
                logger.error(f"Errore di gcloud: {stderr}")
            sys.exit(1)
        else:
            logger.info("'gcloud auth application-default login' completato con successo.")

    except Exception as e:
        logger.error("Errore nell'esecuzione di 'gcloud auth application-default login'.")
        logger.exception(e)
        print(str(e))
        sys.exit(1)

def authenticate(driver, auth_url):
    """
    Automatizza il processo di autenticazione utilizzando Selenium.
    """
    try:
        driver.get(auth_url)
        logger.info(f"Navigato all'URL di autenticazione: {auth_url}")
        time.sleep(5)

        # Step 1: Inserisci l'Email di Google
        email_field = wait_for_element(driver, By.ID, "identifierId")
        if not email_field:
            raise Exception("Campo Email non trovato.")

        email_field.clear()
        email_field.send_keys(USERNAME_FIRST)
        logger.info("Inserito il primo username (Email).")

        next_button = wait_for_element(driver, By.XPATH, "//span[contains(text(), 'Avanti')]")
        if not next_button:
            raise Exception("Pulsante 'Avanti' non trovato dopo l'inserimento dell'Email.")

        next_button.click()
        logger.info("Cliccato il pulsante 'Avanti' dopo l'Email.")
        time.sleep(5)

        # Step 2: Inserisci le Credenziali Enterprise
        username_field = wait_for_element(driver, By.NAME, "USER")
        if not username_field:
            raise Exception("Campo Username Enterprise non trovato.")

        username_field.clear()
        username_field.send_keys(USERNAME_SECOND)
        logger.info("Inserito il secondo username.")

        password_field = wait_for_element(driver, By.ID, "id_password")
        if not password_field:
            raise Exception("Campo Password non trovato.")

        password_field.clear()
        password_field.send_keys(DOMAIN_PASSWORD)
        logger.info("Inserita la password.")

        # Step 3: Inserisci automaticamente l'OTP
        secret_key = load_secret_key()
        if not secret_key:
            raise Exception("Chiave segreta per OTP non caricata.")

        otp_code = generate_otp(secret_key)
        if not otp_code:
            raise Exception("Errore nella generazione dell'OTP.")

        otp_field = wait_for_element(driver, By.ID, "id_totp")
        if not otp_field:
            raise Exception("Campo OTP non trovato.")

        otp_field.clear()
        otp_field.send_keys(otp_code)
        logger.info("Inserito l'OTP.")

        login_button = wait_for_element(driver, By.ID, "Login:loginButton")
        if not login_button:
            raise Exception("Pulsante Login non trovato.")

        login_button.click()
        logger.info("Cliccato il pulsante Login.")
        time.sleep(10)

        # Intercetta e clicca il pulsante "Continua" se presente
        consenti_clicked = False
        try:
            logger.info("Attesa del pulsante 'Continua'.")
            continue_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//button[.//span[text()='Continua']]"))
            )
            continue_button.click()
            logger.info("Cliccato il pulsante 'Continua'.")
            time.sleep(5)
        except Exception as e:
            logger.warning("Pulsante 'Continua' non trovato o non cliccabile.")

        # Intercetta e clicca il pulsante "Consenti" se presente
        try:
            logger.info("Attesa del pulsante 'Consenti'.")
            consenti_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//button[.//span[text()='Consenti']]"))
            )
            consenti_button.click()
            logger.info("Cliccato il pulsante 'Consenti'.")
            time.sleep(5)
            consenti_clicked = True
        except Exception as e:
            logger.warning("Pulsante 'Consenti' non trovato o non cliccabile.")

        # L'autenticazione è considerata completata solo se "Consenti" è stato cliccato
        if consenti_clicked:
            logger.info("Processo di autenticazione completato con successo.")
            return True  # Indica che l'autenticazione è riuscita
        else:
            logger.error("Processo di autenticazione non completato: 'Consenti' non cliccato.")
            return False  # Indica che l'autenticazione è fallita

    except Exception as e:
        logger.error(f"Errore durante il processo di autenticazione: {e}")
        return False  # Indica che l'autenticazione è fallita