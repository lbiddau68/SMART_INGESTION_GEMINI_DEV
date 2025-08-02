#!/usr/bin/env python3
"""
Script per l'autenticazione automatica a Google Cloud Platform.
Dopo l'autenticazione, lascia il terminale pronto per l'uso dei comandi gcloud.
"""

import logging
import time
import sys
import subprocess
import re
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.firefox import GeckoDriverManager
import pyotp

# Configura logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Credenziali
USERNAME_FIRST = os.getenv("GCP_USERNAME_FIRST", "37223463@gcloud.telecomitalia.it")
USERNAME_SECOND = os.getenv("GCP_USERNAME_SECOND", "37223463")
DOMAIN_PASSWORD = os.getenv("GCP_DOMAIN_PASSWORD", "Fear$,1810")
OTP_SECRET_KEY_PATH = os.getenv("GCP_OTP_SECRET_KEY", os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config', 'otp_secret.txt'))

def load_secret_key():
    """Carica la chiave segreta per OTP."""
    try:
        with open(OTP_SECRET_KEY_PATH, 'r') as f:
            return f.read().strip()
    except Exception as e:
        logger.error(f"Errore nel caricamento della chiave OTP: {e}")
        return None

def generate_otp(secret_key):
    """Genera OTP."""
    try:
        totp = pyotp.TOTP(secret_key)
        return totp.now()
    except Exception as e:
        logger.error(f"Errore nella generazione OTP: {e}")
        return None

def wait_for_element(driver, by, value, timeout=20):
    """Attende che un elemento sia cliccabile."""
    try:
        return WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((by, value))
        )
    except Exception:
        return None

def authenticate(driver, auth_url):
    """Gestisce il processo di autenticazione."""
    try:
        driver.get(auth_url)
        logger.info("Apertura pagina di login...")
        time.sleep(3)

        # Email Google
        logger.info("Inserimento email Google...")
        email_field = wait_for_element(driver, By.ID, "identifierId")
        if not email_field:
            # Prova con XPath alternativo
            email_field = wait_for_element(driver, By.XPATH, "//input[@type='email']")
        if not email_field:
            raise Exception("Campo email Google non trovato")
        email_field.send_keys(USERNAME_FIRST)
        
        # Cerca il pulsante Avanti/Next in diversi modi
        next_button = None
        for xpath in [
            "//span[contains(text(), 'Avanti')]",
            "//span[contains(text(), 'Next')]",
            "//button[@type='submit']",
            "//div[@role='button']"
        ]:
            next_button = wait_for_element(driver, By.XPATH, xpath)
            if next_button:
                break
        
        if not next_button:
            raise Exception("Pulsante 'Avanti/Next' non trovato")
        next_button.click()
        time.sleep(5)

        # Attendi la pagina di login TIM
        logger.info("Attesa pagina login TIM...")
        time.sleep(5)

        # Username TIM
        logger.info("Inserimento credenziali TIM...")
        username_field = wait_for_element(driver, By.NAME, "USER")
        if not username_field:
            raise Exception("Campo username TIM non trovato")
        
        username_field.clear()
        username_field.send_keys(USERNAME_SECOND)

        # Password TIM
        password_field = wait_for_element(driver, By.ID, "id_password")
        if not password_field:
            raise Exception("Campo password TIM non trovato")
        
        password_field.clear()
        password_field.send_keys(DOMAIN_PASSWORD)

        # OTP
        logger.info("Gestione OTP...")
        secret_key = load_secret_key()
        if not secret_key:
            raise Exception("Chiave OTP non trovata")
        
        otp = generate_otp(secret_key)
        if not otp:
            raise Exception("Errore nella generazione OTP")

        # Campo OTP
        otp_field = wait_for_element(driver, By.ID, "id_totp")
        if not otp_field:
            raise Exception("Campo OTP non trovato")
        
        otp_field.clear()
        otp_field.send_keys(otp)

        # Login button
        login_button = wait_for_element(driver, By.ID, "Login:loginButton")
        if not login_button:
            raise Exception("Pulsante login TIM non trovato")
        
        login_button.click()
        time.sleep(5)
        
        # Attendi che la pagina si carichi completamente
        time.sleep(10)
        logger.info("Cercando pulsanti di conferma...")
        
        # Prova a trovare e cliccare il pulsante "Continua" o simili
        consenti_clicked = False
        continue_texts = ['Continua', 'Continue', 'Next', 'Avanti']
        
        try:
            # Cerca eventuali iframe e passa ad essi
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if iframes:
                logger.info(f"Trovati {len(iframes)} iframe, provo a cercare i pulsanti in essi")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        for text in continue_texts:
                            try:
                                xpath = f"//button[contains(., '{text}')] | //span[contains(., '{text}')] | //div[contains(., '{text}') and @role='button']"
                                continue_button = WebDriverWait(driver, 5).until(
                                    EC.element_to_be_clickable((By.XPATH, xpath))
                                )
                                continue_button.click()
                                logger.info(f"Cliccato il pulsante '{text}'")
                                time.sleep(5)
                                break
                            except:
                                continue
                        driver.switch_to.default_content()
                    except:
                        driver.switch_to.default_content()
                        continue
            
            # Cerca nel contenuto principale
            for text in continue_texts:
                try:
                    xpath = f"//button[contains(., '{text}')] | //span[contains(., '{text}')] | //div[contains(., '{text}') and @role='button']"
                    continue_button = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, xpath))
                    )
                    continue_button.click()
                    logger.info(f"Cliccato il pulsante '{text}'")
                    time.sleep(5)
                    break
                except:
                    continue
        except Exception as e:
            logger.warning(f"Nessun pulsante 'Continua' trovato: {str(e)}")
        
        # Cerca il pulsante "Consenti" o simili
        consent_texts = ['Consenti', 'Allow', 'Accept', 'Autorizza']
        
        try:
            # Cerca in eventuali iframe
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if iframes:
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        for text in consent_texts:
                            try:
                                xpath = f"//button[contains(., '{text}')] | //span[contains(., '{text}')] | //div[contains(., '{text}') and @role='button']"
                                consenti_button = WebDriverWait(driver, 5).until(
                                    EC.element_to_be_clickable((By.XPATH, xpath))
                                )
                                consenti_button.click()
                                logger.info(f"Cliccato il pulsante '{text}'")
                                time.sleep(5)
                                consenti_clicked = True
                                break
                            except:
                                continue
                        driver.switch_to.default_content()
                        if consenti_clicked:
                            break
                    except:
                        driver.switch_to.default_content()
                        continue
            
            # Cerca nel contenuto principale
            if not consenti_clicked:
                for text in consent_texts:
                    try:
                        xpath = f"//button[contains(., '{text}')] | //span[contains(., '{text}')] | //div[contains(., '{text}') and @role='button']"
                        consenti_button = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, xpath))
                        )
                        consenti_button.click()
                        logger.info(f"Cliccato il pulsante '{text}'")
                        time.sleep(5)
                        consenti_clicked = True
                        break
                    except:
                        continue
        except Exception as e:
            logger.warning(f"Nessun pulsante 'Consenti' trovato: {str(e)}")

        # Verifica se l'autenticazione è stata completata
        if consenti_clicked:
            logger.info("Processo di autenticazione completato con successo.")
            return True
        else:
            # Se non troviamo il pulsante Consenti, potrebbe essere che l'autenticazione sia già completata
            # Verifichiamo l'URL finale
            current_url = driver.current_url
            if "accounts.google.com" not in current_url:
                logger.info("Autenticazione completata (URL non più su accounts.google.com)")
                return True
            else:
                logger.error("Processo di autenticazione non completato: pulsanti non trovati")
                return False

    except Exception as e:
        logger.error(f"Errore durante l'autenticazione: {e}")
        return False

def execute_gcloud_auth(auth_type="application-default", skip_authentication_if_flagged=False):
    """Esegue il comando gcloud auth e gestisce l'autenticazione.

    Args:
        auth_type (str): Tipo di autenticazione ('application-default' o 'login')
        skip_authentication_if_flagged (bool): Se True, salta il processo di autenticazione.
    
    Args:
        auth_type (str): Tipo di autenticazione ('application-default' o 'login')
    
    Returns:
        bool: True se l'autenticazione è riuscita, False altrimenti
    """
    try:
        if skip_authentication_if_flagged:
            logger.info("Autenticazione gcloud saltata (--no-auth specificato). Si assume che l'utente sia già autenticato.")
            # Potremmo voler verificare lo stato attuale del login qui, ma per ora ci fidiamo del flag.
            # Esempio: result = subprocess.run(['gcloud', 'auth', 'print-access-token'], capture_output=True, text=True)
            # if result.returncode == 0 and result.stdout.strip():
            #     logger.info("Token di accesso gcloud valido trovato.")
            #     return True
            # else:
            #     logger.warning("Nessun token di accesso gcloud valido trovato, nonostante --no-auth.")
            #     return False # O True se vogliamo comunque procedere fidandoci
            return True # Assumiamo che sia gestita

        cmd = ['gcloud', 'auth']
        if auth_type == "application-default":
            cmd.extend(['application-default', 'login'])
        else:
            cmd.append('login')
            
        logger.info(f"Inizio esecuzione di '{' '.join(cmd)}'")
        
        # Avvia il processo gcloud
        process = subprocess.Popen(
            cmd,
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

            service = FirefoxService(GeckoDriverManager().install())
            driver = webdriver.Firefox(service=service, options=firefox_options)
            
            try:
                # Automatizza l'autenticazione utilizzando Selenium
                logger.info("Avvio del processo di autenticazione automatizzata.")
                success = authenticate(driver, url)
                if not success:
                    logger.error("Autenticazione automatizzata fallita.")
                    return False
                logger.info("Autenticazione automatizzata completata con successo.")
                
                logger.info("Autenticazione completata. Processo 'gcloud' dovrebbe terminare.")
            except Exception as e:
                logger.error("Errore durante l'autenticazione automatizzata.")
                logger.exception(e)
                return False
            finally:
                # Chiudi il driver Selenium
                driver.quit()
                logger.info("Driver Selenium chiuso correttamente dopo l'autenticazione.")
        
        else:
            logger.error("Non è stato possibile estrarre l'URL di autenticazione dall'output di gcloud.")
            stderr = process.stderr.read()
            if stderr:
                logger.error(f"Errore di gcloud: {stderr}")
            return False
        
        # Attende la terminazione del processo
        logger.info("Attesa della terminazione del processo gcloud.")
        process.wait()
        
        if process.returncode != 0:
            logger.error(f"gcloud auth {auth_type} è fallito.")
            stderr = process.stderr.read()
            if stderr:
                logger.error(f"Errore di gcloud: {stderr}")
            return False
            
        logger.info(f"'gcloud auth {auth_type}' completato con successo.")
        return True

    except Exception as e:
        logger.error(f"Errore nell'esecuzione di 'gcloud auth {auth_type}'.")
        logger.exception(e)
        return False

def authenticate_gcloud(auth_type="both"):
    """Esegue l'autenticazione a Google Cloud.
    
    Args:
        auth_type (str): Tipo di autenticazione da eseguire.
            - "application-default": Solo per le API
            - "login": Solo per il terminale
            - "both": Entrambe le autenticazioni (default)
    
    Returns:
        bool: True se l'autenticazione è riuscita, False altrimenti
    """
    try:
        print("\n🔐 Avvio autenticazione Google Cloud...\n")
        
        if auth_type in ["application-default", "both"]:
            print("\n1. Configurazione delle credenziali per le applicazioni...")
            if not execute_gcloud_auth("application-default"):
                raise Exception("Configurazione delle credenziali per le applicazioni fallita")
        
        if auth_type in ["login", "both"]:
            print("\n2. Configurazione delle credenziali per il terminale...")
            if not execute_gcloud_auth("login"):
                raise Exception("Configurazione delle credenziali per il terminale fallita")
        
        print("\n✅ Autenticazione completata con successo!")
        print("\nOra puoi usare i comandi gcloud sia nelle applicazioni che nel terminale.")
        print("Prova ad esempio:")
        print("  gcloud projects list")
        print("  gcloud config list")
        print("  gcloud auth list\n")
        
        return True

    except Exception as e:
        print(f"\n❌ Errore: {e}")
        return False

def main():
    """Funzione principale quando eseguito come script."""
    success = authenticate_gcloud()
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
