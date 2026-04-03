/*
 * RFID Smart Attendance System - Firmware
 * Board: Arduino Uno
 * Module: RC522 RFID Reader, I2C LCD 16x2, Buzzer, LEDs
 */

#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// Pins
#define RST_PIN         9          
#define SS_PIN          10         
#define BUZZER_PIN      8
#define GREEN_LED       7
#define RED_LED         6

MFRC522 mfrc522(SS_PIN, RST_PIN);  // Create MFRC522 instance
LiquidCrystal_I2C lcd(0x27, 16, 2); // Set the LCD address to 0x27 for a 16 chars and 2 line display

void setup() {
  Serial.begin(9600);   
  while (!Serial);      
  SPI.begin();          
  mfrc522.PCD_Init();   
  
  // Initialize LCD
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("AURA RFID System");
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");
  
  // Pin modes
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  
  // Test Outputs
  digitalWrite(GREEN_LED, HIGH);
  delay(200);
  digitalWrite(GREEN_LED, LOW);
  digitalWrite(RED_LED, HIGH);
  delay(200);
  digitalWrite(RED_LED, LOW);
  
  delay(1000);
  showDefaultMessage();
  Serial.println(F("SYSTEM_READY"));
}

void showDefaultMessage() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Scan RFID Card");
  lcd.setCursor(0, 1);
  lcd.print("Ready to Sync...");
}

void loop() {
  // Check for feedback sequence from Python (OK:Name, DUP:Name, ERR:Msg)
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    
    if (input.startsWith("OK:")) {
      String name = input.substring(3);
      handleSuccess(name);
    } 
    else if (input.startsWith("DUP:")) {
      String name = input.substring(4);
      handleDuplicate(name);
    }
    else if (input.startsWith("ERR:")) {
      String msg = input.substring(4);
      handleError(msg);
    }
  }

  // RFID Scan Logic
  if (!mfrc522.PICC_IsNewCardPresent()) return;
  if (!mfrc522.PICC_ReadCardSerial()) return;

  String content = "";
  for (byte i = 0; i < mfrc522.uid.size; i++) {
     content.concat(String(mfrc522.uid.uidByte[i] < 0x10 ? "0" : ""));
     content.concat(String(mfrc522.uid.uidByte[i], HEX));
  }
  content.toUpperCase();
  
  // Notify Scan
  lcd.clear();
  lcd.print("Card Scanned:");
  lcd.setCursor(0, 1);
  lcd.print(content);
  
  Serial.print("UID:");
  Serial.println(content);

  mfrc522.PICC_HaltA();
  mfrc522.PCD_StopCrypto1();
  
  // Wait for serial response or timeout
  unsigned long startWait = millis();
  while (millis() - startWait < 2000) {
    if (Serial.available() > 0) break;
  }
}

void handleSuccess(String name) {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Welcome!");
  lcd.setCursor(0, 1);
  lcd.print(name.substring(0, 16));
  
  digitalWrite(GREEN_LED, HIGH);
  tone(BUZZER_PIN, 1000, 200);
  delay(2000);
  digitalWrite(GREEN_LED, LOW);
  showDefaultMessage();
}

void handleDuplicate(String name) {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Already Marked!");
  lcd.setCursor(0, 1);
  lcd.print(name.substring(0, 16));
  
  digitalWrite(RED_LED, HIGH);
  tone(BUZZER_PIN, 500, 500);
  delay(2000);
  digitalWrite(RED_LED, LOW);
  showDefaultMessage();
}

void handleError(String msg) {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Access Denied");
  lcd.setCursor(0, 1);
  lcd.print(msg.substring(0, 16));
  
  for(int i=0; i<3; i++) {
    digitalWrite(RED_LED, HIGH);
    tone(BUZZER_PIN, 200, 100);
    delay(100);
    digitalWrite(RED_LED, LOW);
    delay(100);
  }
  delay(1000);
  showDefaultMessage();
}
