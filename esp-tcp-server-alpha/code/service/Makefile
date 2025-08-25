BINDIR = /usr/local/bin
CONFIGDIR = /etc/esp-tcp-server

SRCDIR = ./src
BUILDDIR = ./build
CERTDIR = $(CONFIGDIR)/certs
CONFIGFILE = $(CONFIGDIR)/server.conf

CC = gcc
CFLAGS = -Wall -Wextra -DUSE_SYSTEMD -I/usr/include/openssl
LDFLAGS = -lssl -lcrypto
TARGET = esp-tcp-server
SOURCES = $(wildcard $(SRCDIR)/*.c)
OBJECTS = $(patsubst $(SRCDIR)/%.c, $(BUILDDIR)/%.o, $(SOURCES))

DAYS_VALID = 365

GET_COUNTRY = $(shell \
	if [ -f "/etc/locale.conf" ]; then \
		source /etc/locale.conf 2>/dev/null; \
	elif [ -f "/etc/default/locale" ]; then \
		source /etc/default/locale 2>/dev/null; \
	fi; \
	locale_country=$${LANG%%_*}; \
	locale_country=$${locale_country%.*}; \
	if [ -n "$$locale_country" ] && [ "$$locale_country" != "C" ] && [ "$$locale_country" != "POSIX" ]; then \
		echo "$$locale_country" | tr '[:lower:]' '[:upper:]' | cut -c1-2; \
	else \
		curl -s ipinfo.io/country 2>/dev/null || echo "??"; \
	fi)

COUNTRY_CODE := $(call GET_COUNTRY)
CERT_C := $(or $(COUNTRY_CODE),BG)

OS_INFO := $(wildcard /etc/os-release)
OS_NAME := $(shell awk -F= '/^ID=/ {print $$2}' "$(OS_INFO)" 2>/dev/null | tr -d '"' | tr ' ' '_')
CERT_ST := $(or $(OS_NAME),Linux_System)

TZ_INFO := $(shell readlink /etc/localtime 2>/dev/null || echo UTC)
LOCALITY := $(subst /usr/share/zoneinfo/,,$(TZ_INFO))
CERT_L := $(or $(firstword $(subst /, ,$(LOCALITY))),Local)

USER_NAME := $(shell [ -n "$$SUDO_USER" ] && echo "$$SUDO_USER" || whoami)
CERT_O := motion-glove-user-$(USER_NAME)


.PHONY: all install uninstall clean create-config regenerate-certs clean-certs clean-config \
        clean-service clean-system check-deps

all: check-deps $(BUILDDIR)/$(TARGET)
	@echo "Build completed"

$(BUILDDIR)/$(TARGET): $(OBJECTS)
	@mkdir -p $(@D)
	@$(CC) $(OBJECTS) -o $@ $(LDFLAGS)

$(BUILDDIR)/%.o: $(SRCDIR)/%.c $(wildcard $(SRCDIR)/*.h)
	@mkdir -p $(@D)
	@$(CC) $(CFLAGS) -c $< -o $@

install: all
	@make generate-certs
	@make create-config
	@make install-system
	@echo "Installation completed"


regenerate-certs: clean-certs generate-certs
	@echo "Certificates regenerated"

generate-certs:
	@echo "Generating SSL certificates"
	@mkdir -p "$(CERTDIR)"

	@echo "Generating CA certificate"
	@openssl req -x509 -newkey rsa:4096 -nodes -sha256 -days 3650 \
		-keyout "$(CERTDIR)/ca.key" -out "$(CERTDIR)/ca.crt" \
		-subj "/C=$(CERT_C)/ST=$(CERT_ST)/L=$(CERT_L)/O=$(CERT_O)/CN=Motion Glove Root CA" \
		-addext "basicConstraints=critical,CA:TRUE" \
		-addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null || \
		{ echo "CA generation failed"; exit 1; }

	@echo "Generating server key"
	@openssl genrsa -out "$(CERTDIR)/server.key" 2048 2>/dev/null || \
		{ echo "Server key generation failed"; exit 1; }

	@echo "[req]" > "$(CERTDIR)/server.cnf"
	@echo "distinguished_name = req_distinguished_name" >> "$(CERTDIR)/server.cnf"
	@echo "req_extensions = v3_req" >> "$(CERTDIR)/server.cnf"
	@echo "[req_distinguished_name]" >> "$(CERTDIR)/server.cnf"
	@echo "[v3_req]" >> "$(CERTDIR)/server.cnf"
	@echo "basicConstraints = CA:FALSE" >> "$(CERTDIR)/server.cnf"
	@echo "keyUsage = digitalSignature, keyEncipherment" >> "$(CERTDIR)/server.cnf"
	@echo "extendedKeyUsage = serverAuth" >> "$(CERTDIR)/server.cnf"
	@echo "subjectAltName = @alt_names" >> "$(CERTDIR)/server.cnf"
	@echo "[alt_names]" >> "$(CERTDIR)/server.cnf"
	@echo "DNS.1 = localhost" >> "$(CERTDIR)/server.cnf"
	@echo "DNS.2 = $(HOSTNAME)" >> "$(CERTDIR)/server.cnf"
	@echo "IP.1 = 127.0.0.1" >> "$(CERTDIR)/server.cnf"

	@echo "Generating server CSR"
	@openssl req -new -key "$(CERTDIR)/server.key" \
		-out "$(CERTDIR)/server.csr" \
		-subj "/C=$(CERT_C)/ST=$(CERT_ST)/L=$(CERT_L)/O=$(CERT_O)/CN=Motion Glove Server" \
		-config "$(CERTDIR)/server.cnf" 2>/dev/null || \
		{ echo "CSR generation failed"; exit 1; }

	@echo "Signing server certificate"
	@openssl x509 -req -in "$(CERTDIR)/server.csr" \
		-CA "$(CERTDIR)/ca.crt" -CAkey "$(CERTDIR)/ca.key" -CAcreateserial \
		-out "$(CERTDIR)/server.crt" -sha256 -days $(DAYS_VALID) \
		-extfile "$(CERTDIR)/server.cnf" -extensions v3_req 2>/dev/null || \
		{ echo "Certificate signing failed"; exit 1; }

	@openssl verify -CAfile "$(CERTDIR)/ca.crt" "$(CERTDIR)/server.crt" >/dev/null 2>&1 || \
		{ echo "Certificate verification failed"; exit 1; }

	@chmod 400 "$(CERTDIR)/"*.key
	@chmod 444 "$(CERTDIR)/"*.crt
	@chmod 700 "$(CERTDIR)"
	
	@rm -f "$(CERTDIR)/server.cnf" "$(CERTDIR)/server.csr" "$(CERTDIR)/ca.srl"
	@echo "Certificates generated"


# New function to create default config without user prompts
create-config: clean-config
	@echo "Creating default server configuration"
	@mkdir -p $(CONFIGDIR)
	@echo "PORT=2000" > $(CONFIGFILE)
	@echo "LOG_LEVEL=INFO" >> $(CONFIGFILE)
	@echo "Default configuration created at $(CONFIGFILE)"


install-system:
	@echo "Installing system components"
	@mkdir -p $(BINDIR) $(CONFIGDIR)
	@install -m 755 $(BUILDDIR)/$(TARGET) $(BINDIR)/
	@install -m 644 ./systemd/$(TARGET).service /etc/systemd/system/
	@chmod 600 $(CERTDIR)/*.key
	@chmod 644 $(CERTDIR)/*.crt $(CONFIGFILE)
	@systemctl daemon-reload
	@systemctl enable --now $(TARGET).service
	@. $(CONFIGFILE); \
	echo "Service started with PORT=$$PORT LOG_LEVEL=$$LOG_LEVEL"
	

clean:
	@echo "Removing build artifacts"
	@rm -rf $(BUILDDIR)
	@echo "Clean completed"

uninstall:
	@echo "Proceeding with uninstallation"
	@make clean-system
	@rmdir $(CONFIGDIR) 2>/dev/null || true
	@echo "Uninstallation completed"

clean-service:
	@-systemctl stop $(TARGET).service 2>/dev/null || true
	@-systemctl disable $(TARGET).service 2>/dev/null || true
	@-rm -f /etc/systemd/system/$(TARGET).service
	@systemctl daemon-reload || true

clean-config:
	@echo "Removing configuration"
	@if [ -f $(CONFIGFILE) ]; then \
		echo "Existing configuration found - creating backup"; \
		cp $(CONFIGFILE) $(CONFIGFILE).bak; \
	fi
	@rm -f $(CONFIGFILE)

clean-certs:
	@echo "Removing certificates"
	@rm -rf $(CERTDIR)

clean-system: clean-service clean-config clean-certs
	@echo "Removing binaries"
	@-rm -f $(BINDIR)/$(TARGET)


status:
	@echo "\nSYSTEM STATUS"
	@printf "Binary:        "; ls $(BINDIR)/$(TARGET) 2>/dev/null || echo "Not installed"
	@printf "Build Dir:     "; ls -d $(BUILDDIR) 2>/dev/null || echo "Not built"
	@printf "Config:        "; ls $(CONFIGFILE) 2>/dev/null || echo "Not configured"
	@printf "Service:       "; systemctl is-active $(TARGET).service 2>/dev/null || echo "Not running"
	@printf "Certificates:  "; ls $(CERTDIR)/server.crt 2>/dev/null || echo "Not generated"


check-deps:
	@for cmd in $(CC) openssl systemctl; do \
		command -v "$$cmd" >/dev/null || { \
			echo "Missing required command: $$cmd"; \
			exit 1; \
		}; \
	done
	@echo "All dependencies verified"