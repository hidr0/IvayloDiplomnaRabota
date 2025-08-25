
SYSCONFDIR ?= /etc
CONFIGDIR = $(SYSCONFDIR)/esp-tcp-server
SERVER_CERT_DIR ?= $(CONFIGDIR)/certs
CLIENT_CERT_DIR = ./certs
DAYS_VALID = 365

export IDF_PATH ?= /home/lenovo/esp/esp-idf
export IDF_PATH_FORCE=1
PORT ?= /dev/ttyUSB0

.PHONY: all build flash monitor clean ensure-certs generate-certs clean-certs

all: build flash

ensure-certs:
	make regenerate-certs

build: ensure-certs
	@echo "Building project..."
	@. "$(IDF_PATH)/export.sh" && \
		idf.py build

flash:
	@echo "Flashing application and certificates..."
	@. "$(IDF_PATH)/export.sh" && \
		idf.py -p "$(PORT)" flash

monitor:
	@echo "Starting serial monitor..."
	@. "$(IDF_PATH)/export.sh" && \
		idf.py -p "$(PORT)" monitor

clean: clean-certs
	@echo "Cleaning build artifacts..."
	@. "$(IDF_PATH)/export.sh" && \
		idf.py fullclean


regenerate-certs: 
	@sudo $(MAKE) clean-certs
	@sudo $(MAKE) generate-certs

generate-certs:
	@# Create client cert directory
	@mkdir -p "$(CLIENT_CERT_DIR)"
	@# Check for CA certificate and key
	@if [ ! -f "$(SERVER_CERT_DIR)/ca.crt" ]; then \
		echo "Server CA certificate not found at $(SERVER_CERT_DIR)/ca.crt"; \
		echo "Please run 'sudo make generate-certs' in the server directory first"; \
		exit 1; \
	fi
	@if [ ! -r "$(SERVER_CERT_DIR)/ca.crt" ]; then \
		echo "Cannot read server CA certificate. Permission denied"; \
		echo "Please ensure you have read access to $(SERVER_CERT_DIR)/ca.crt"; \
		exit 1; \
	fi
	@# Check CA key with more detailed error messages
	@if [ ! -f "$(SERVER_CERT_DIR)/ca.key" ]; then \
		echo "Server CA key not found at $(SERVER_CERT_DIR)/ca.key"; \
		echo "Please run 'sudo make generate-certs' in the server directory first"; \
		exit 1; \
	fi
	@if [ ! -r "$(SERVER_CERT_DIR)/ca.key" ]; then \
		echo "Cannot read server CA key. Permission denied"; \
		echo "Please run this command with sudo or ensure proper permissions"; \
		exit 1; \
	fi
	@echo "Generating client certificates in $(CLIENT_CERT_DIR)"
	@# Generate client key
	@openssl genrsa -out "$(CLIENT_CERT_DIR)/client.key" 2048 2>/dev/null
	@# Create a unique client identifier using a different approach
	@client_id=$$(whoami)-$$(hostname)-$$(date +%Y%m%d); \
		echo "client_id=$$client_id" > "$(CLIENT_CERT_DIR)/.client_id"; \
		echo "Using client identifier: $$client_id";
	@# Create client extensions config
	@echo "[req]" > "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "distinguished_name = req_distinguished_name" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "req_extensions = v3_req" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "[req_distinguished_name]" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "[v3_req]" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "basicConstraints = CA:FALSE" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "keyUsage = digitalSignature, keyEncipherment" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@echo "extendedKeyUsage = clientAuth" >> "$(CLIENT_CERT_DIR)/client_ext.cnf"
	@# Create CSR with the client identifier (reading back from the saved file)
	@client_id=$$(cat "$(CLIENT_CERT_DIR)/.client_id" | cut -d= -f2); \
		openssl req -new -key "$(CLIENT_CERT_DIR)/client.key" \
		-out "$(CLIENT_CERT_DIR)/client.csr" \
		-subj "/CN=client-$$client_id" \
		-config "$(CLIENT_CERT_DIR)/client_ext.cnf" 2>/dev/null || \
		{ echo "CSR generation failed"; exit 1; }
	@# Sign client certificate
	@openssl x509 -req -in "$(CLIENT_CERT_DIR)/client.csr" \
		-CA "$(SERVER_CERT_DIR)/ca.crt" \
		-CAkey "$(SERVER_CERT_DIR)/ca.key" \
		-CAcreateserial \
		-out "$(CLIENT_CERT_DIR)/client.crt" \
		-sha256 \
		-days $(DAYS_VALID) \
		-extfile "$(CLIENT_CERT_DIR)/client_ext.cnf" \
		-extensions v3_req 2>/dev/null || \
		{ echo "Certificate signing failed"; exit 1; }
	@# Copy CA certificate
	@cp "$(SERVER_CERT_DIR)/ca.crt" "$(CLIENT_CERT_DIR)/ca.crt" || \
		{ echo "Failed to copy CA certificate"; exit 1; }
	@# Validate certificate chain
	@openssl verify -CAfile "$(CLIENT_CERT_DIR)/ca.crt" "$(CLIENT_CERT_DIR)/client.crt" >/dev/null 2>&1 || \
		{ echo "Certificate chain verification failed"; exit 1; }
	@# Set proper permissions
	@chmod 644 "$(CLIENT_CERT_DIR)/client.crt" "$(CLIENT_CERT_DIR)/ca.crt"
	@chmod 600 "$(CLIENT_CERT_DIR)/client.key"
	@# Cleanup temporary files
	@rm -f "$(CLIENT_CERT_DIR)/client.csr" "$(CLIENT_CERT_DIR)/client_ext.cnf" "$(CLIENT_CERT_DIR)/ca.srl" 2>/dev/null || true
	@# Ensure proper line endings
	@if command -v dos2unix >/dev/null 2>&1; then \
		dos2unix -q "$(CLIENT_CERT_DIR)/"*.crt "$(CLIENT_CERT_DIR)/"*.key 2>/dev/null || true; \
	fi
	@echo "Client certificates generated successfully"

	@# Fix ownership and permissions
	@current_user=$$(whoami); \
	if [ "$$current_user" = "root" ]; then \
		real_user=$${SUDO_USER:-$$LOGNAME}; \
		echo "Setting ownership to $$real_user"; \
		chown -R $$real_user:$$real_user "$(CLIENT_CERT_DIR)"; \
	fi

clean-certs:
	@echo "Cleaning client certificates"
	@sudo rm -rf "$(CLIENT_CERT_DIR)"
	@echo "Client certificates cleaned"