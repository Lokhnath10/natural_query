document.addEventListener("DOMContentLoaded", () => {
    // App State
    let geminiApiKey = sessionStorage.getItem("gemini_api_key") || "";
    let activeSchema = null;

    // DOM Elements
    const queryForm = document.getElementById("query-form");
    const naturalQueryInput = document.getElementById("natural-query-input");
    const btnSubmitQuery = document.getElementById("btn-submit-query");
    const chatHistory = document.getElementById("chat-history");
    const schemaLoader = document.getElementById("schema-loader");
    const schemaExplorer = document.getElementById("schema-explorer");
    const btnSettings = document.getElementById("btn-settings");
    const settingsModal = document.getElementById("settings-modal");
    const btnCloseModal = document.getElementById("btn-close-modal");
    const apiKeyInput = document.getElementById("api-key-input");
    const btnToggleKeyVisibility = document.getElementById("btn-toggle-key-visibility");
    const btnSaveSettings = document.getElementById("btn-save-settings");
    const btnCancelSettings = document.getElementById("btn-cancel-settings");
    const btnRemoveSettings = document.getElementById("btn-remove-settings");
    const modalFeedback = document.getElementById("modal-feedback");
    
    // Upload DB Elements
    const btnUploadDb = document.getElementById("btn-upload-db");
    const dbUploadInput = document.getElementById("db-upload-input");
    const dbStatusLabel = document.querySelector("#db-status .status-label");
    
    // Sandbox Elements
    const sqlSandbox = document.getElementById("sql-sandbox");
    const btnToggleSandbox = document.getElementById("btn-toggle-sandbox");
    const btnCloseSandbox = document.getElementById("btn-close-sandbox");
    const rawSqlEditor = document.getElementById("raw-sql-editor");
    const btnRunSql = document.getElementById("btn-run-sql");
    const btnClearSql = document.getElementById("btn-clear-sql");

    // Initialize App
    init();

    function init() {
        // Load Database Schema
        loadSchema();

        // Event Listeners
        queryForm.addEventListener("submit", handleQuerySubmit);
        btnSettings.addEventListener("click", openSettings);
        btnCloseModal.addEventListener("click", closeSettings);
        btnCancelSettings.addEventListener("click", closeSettings);
        btnSaveSettings.addEventListener("click", saveSettings);
        if (btnRemoveSettings) {
            btnRemoveSettings.addEventListener("click", removeSettings);
        }
        
        // Toggle Key Visibility
        btnToggleKeyVisibility.addEventListener("click", () => {
            const isPassword = apiKeyInput.type === "password";
            apiKeyInput.type = isPassword ? "text" : "password";
            btnToggleKeyVisibility.querySelector("i").className = isPassword ? "fa-solid fa-eye-slash" : "fa-solid fa-eye";
        });

        // Sandbox toggling & closing
        if (btnToggleSandbox) {
            btnToggleSandbox.addEventListener("click", () => {
                sqlSandbox.classList.toggle("hidden");
                if (!sqlSandbox.classList.contains("hidden")) {
                    rawSqlEditor.focus();
                }
            });
        }

        if (btnCloseSandbox) {
            btnCloseSandbox.addEventListener("click", () => {
                sqlSandbox.classList.add("hidden");
            });
        }

        btnRunSql.addEventListener("click", runCustomSql);
        btnClearSql.addEventListener("click", () => {
            rawSqlEditor.value = "";
        });

        // Click handler for Quick Examples
        document.addEventListener("click", (e) => {
            const exampleBtn = e.target.closest(".example-btn");
            if (exampleBtn) {
                const queryText = exampleBtn.getAttribute("data-query");
                naturalQueryInput.value = queryText;
                naturalQueryInput.focus();
                // Auto submit
                queryForm.dispatchEvent(new Event("submit"));
            }
        });

        // DB Upload Listeners
        if (btnUploadDb && dbUploadInput) {
            btnUploadDb.addEventListener("click", () => {
                dbUploadInput.click();
            });
            dbUploadInput.addEventListener("change", handleDbUpload);
        }

        // Populate API Key in input field if saved
        if (geminiApiKey) {
            apiKeyInput.value = geminiApiKey;
        }
    }

    // Modal Control
    function openSettings() {
        settingsModal.classList.remove("hidden");
        apiKeyInput.focus();
    }

    function closeSettings() {
        settingsModal.classList.add("hidden");
        modalFeedback.classList.add("hidden");
    }

    async function saveSettings() {
        const key = apiKeyInput.value.trim();
        if (!key) {
            showModalFeedback("Please enter a valid API Key.", "error");
            return;
        }

        try {
            btnSaveSettings.disabled = true;
            btnSaveSettings.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Saving...';
            
            const response = await fetch("/api/save-config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ api_key: key })
            });
            
            const result = await response.json();
            if (result.success) {
                geminiApiKey = key;
                sessionStorage.setItem("gemini_api_key", key);
                showModalFeedback(result.message, "success");
                setTimeout(() => {
                    closeSettings();
                    btnSaveSettings.disabled = false;
                    btnSaveSettings.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> <span>Save Configuration</span>';
                }, 1000);
            } else {
                showModalFeedback("Failed to save key: " + result.error, "error");
                btnSaveSettings.disabled = false;
                btnSaveSettings.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> <span>Save Configuration</span>';
            }
        } catch (error) {
            showModalFeedback("Network error. Could not connect to API server.", "error");
            btnSaveSettings.disabled = false;
            btnSaveSettings.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> <span>Save Configuration</span>';
        }
    }

    async function removeSettings() {
        try {
            btnRemoveSettings.disabled = true;
            btnRemoveSettings.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Removing...';
            
            const response = await fetch("/api/remove-config", {
                method: "POST"
            });
            
            const result = await response.json();
            if (result.success) {
                geminiApiKey = "";
                sessionStorage.removeItem("gemini_api_key");
                apiKeyInput.value = "";
                showModalFeedback(result.message, "success");
                
                // Add a confirmation bubble in the chat console
                createMessageBubble("System Diagnostics", `
                    <div class="alert-box info" style="border-color: rgba(239, 68, 68, 0.2); background: rgba(239, 68, 68, 0.08); color: #fca5a5;">
                        <i class="fa-solid fa-trash-can" style="color: var(--danger);"></i>
                        <div>
                            <h4 style="font-weight:700; margin-bottom:0.15rem; color: var(--danger);">Key removed successfully</h4>
                        </div>
                    </div>
                `);

                setTimeout(() => {
                    closeSettings();
                    btnRemoveSettings.disabled = false;
                    btnRemoveSettings.innerHTML = '<i class="fa-solid fa-trash-can"></i> <span>Remove Key</span>';
                }, 1000);
            } else {
                showModalFeedback("Failed to remove key: " + result.error, "error");
                btnRemoveSettings.disabled = false;
                btnRemoveSettings.innerHTML = '<i class="fa-solid fa-trash-can"></i> <span>Remove Key</span>';
            }
        } catch (error) {
            showModalFeedback("Network error. Could not connect to API server.", "error");
            btnRemoveSettings.disabled = false;
            btnRemoveSettings.innerHTML = '<i class="fa-solid fa-trash-can"></i> <span>Remove Key</span>';
        }
    }

    function showModalFeedback(msg, type) {
        modalFeedback.textContent = msg;
        modalFeedback.className = `feedback-msg ${type}`;
        modalFeedback.classList.remove("hidden");
    }

    // Custom SQLite Database Upload Handler
    async function handleDbUpload(e) {
        const file = e.target.files[0];
        if (!file) return;

        // Verify file extension
        const ext = file.name.split('.').pop().toLowerCase();
        if (!['db', 'sqlite', 'sqlite3', 'csv'].includes(ext)) {
            createMessageBubble("System Diagnostics", `
                <div class="alert-box error">
                    <i class="fa-solid fa-circle-xmark"></i>
                    <div>
                        <h4 style="font-weight:700; margin-bottom:0.15rem;">Invalid File Type</h4>
                        <p style="font-size:0.78rem;">Please upload a valid database (.db, .sqlite) or CSV file (.csv).</p>
                    </div>
                </div>
            `);
            dbUploadInput.value = "";
            return;
        }

        // Show uploading state in the upload button
        const origBtnText = btnUploadDb.innerHTML;
        btnUploadDb.disabled = true;
        btnUploadDb.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> <span>Uploading...</span>';

        // Also show schema loader
        schemaExplorer.classList.add("hidden");
        schemaLoader.innerHTML = `
            <div class="spinner"></div>
            <p>Uploading and analyzing database...</p>
        `;
        schemaLoader.classList.remove("hidden");

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("/api/upload-db", {
                method: "POST",
                body: formData
            });

            const result = await response.json();

            if (result.success) {
                // Update active schema & filename in top right status
                activeSchema = result.schema;
                renderSchema(activeSchema);

                if (dbStatusLabel) {
                    dbStatusLabel.textContent = `SQLite: ${result.filename}`;
                }

                // Add success message bubble in chat
                createMessageBubble("System Diagnostics", `
                    <div class="alert-box info" style="border-color: rgba(16, 185, 129, 0.2); background: rgba(16, 185, 129, 0.08); color: #a7f3d0;">
                        <i class="fa-solid fa-circle-check" style="color: var(--success);"></i>
                        <div>
                            <h4 style="font-weight:700; margin-bottom:0.15rem; color: var(--success);">Database Switched Successfully</h4>
                            <p style="font-size:0.78rem;">Active database has been updated to <strong>${result.filename}</strong>. The schema has been reloaded and is ready for NLP queries.</p>
                        </div>
                    </div>
                `);

            } else {
                schemaLoader.innerHTML = `<p class="error-msg"><i class="fa-solid fa-triangle-exclamation"></i> Upload failed.</p>`;
                createMessageBubble("System Diagnostics", `
                    <div class="alert-box error">
                        <i class="fa-solid fa-circle-xmark"></i>
                        <div>
                            <h4 style="font-weight:700; margin-bottom:0.15rem;">Database Upload Error</h4>
                            <p style="font-size:0.78rem;">${result.error || "An unknown error occurred during upload."}</p>
                        </div>
                    </div>
                `);
                loadSchema();
            }
        } catch (error) {
            schemaLoader.innerHTML = `<p class="error-msg"><i class="fa-solid fa-triangle-exclamation"></i> Connection error.</p>`;
            createMessageBubble("System Diagnostics", `
                <div class="alert-box error">
                    <i class="fa-solid fa-circle-xmark"></i>
                    <div>
                        <h4 style="font-weight:700; margin-bottom:0.15rem;">Network Error</h4>
                        <p style="font-size:0.78rem;">Failed to connect to the server for uploading. Please verify that the server is running.</p>
                    </div>
                </div>
            `);
            loadSchema();
        } finally {
            // Restore button text
            btnUploadDb.disabled = false;
            btnUploadDb.innerHTML = origBtnText;
            // Clear file input
            dbUploadInput.value = "";
        }
    }

    // Dynamic Database Schema Explorer
    async function loadSchema() {
        try {
            const response = await fetch("/api/schema");
            const data = await response.json();
            
            if (data.success) {
                activeSchema = data.schema;
                renderSchema(activeSchema);
            } else {
                schemaLoader.innerHTML = `<p class="error-msg"><i class="fa-solid fa-triangle-exclamation"></i> Error loading schema.</p>`;
            }
        } catch (error) {
            schemaLoader.innerHTML = `<p class="error-msg"><i class="fa-solid fa-triangle-exclamation"></i> Offline.</p>`;
        }
    }

    function renderSchema(schema) {
        schemaLoader.classList.add("hidden");
        schemaExplorer.innerHTML = "";
        schemaExplorer.classList.remove("hidden");

        for (const [tableName, tableData] of Object.entries(schema)) {
            const card = document.createElement("div");
            card.className = "schema-table-card";

            const header = document.createElement("div");
            header.className = "schema-table-header";
            header.innerHTML = `
                <div class="table-title">
                    <i class="fa-solid fa-table"></i>
                    <span>${tableName}</span>
                </div>
                <div class="table-header-meta">
                    <span class="table-row-count-badge">${tableData.row_count} rows</span>
                    <i class="fa-solid fa-chevron-down chevron-icon"></i>
                </div>
            `;

            const colsContainer = document.createElement("div");
            colsContainer.className = "schema-table-cols";

            // Render columns
            tableData.columns.forEach(col => {
                const colItem = document.createElement("div");
                colItem.className = "col-item";
                
                let keyMarkup = "";
                if (col.pk) {
                    keyMarkup = `<i class="fa-solid fa-key col-key-icon pk" title="Primary Key"></i>`;
                } else {
                    // Check if it's a foreign key
                    const isFk = tableData.foreign_keys.some(fk => fk.from === col.name);
                    if (isFk) {
                        keyMarkup = `<i class="fa-solid fa-link col-key-icon fk" title="Foreign Key"></i>`;
                    }
                }

                colItem.innerHTML = `
                    <div class="col-name-wrapper">
                        ${keyMarkup}
                        <span class="col-name">${col.name}</span>
                    </div>
                    <span class="col-type">${col.type.toLowerCase()}</span>
                `;
                colsContainer.appendChild(colItem);
            });

            card.appendChild(header);
            card.appendChild(colsContainer);

            // Collapsible accordion behavior
            header.addEventListener("click", () => {
                const isActive = card.classList.contains("active");
                // Close others
                document.querySelectorAll(".schema-table-card").forEach(c => c.classList.remove("active"));
                if (!isActive) {
                    card.classList.add("active");
                }
            });

            schemaExplorer.appendChild(card);
        }
    }

    // Chat Interface Methods
    function createMessageBubble(sender, contentHTML, isUser = false) {
        // Remove welcome card if it exists
        const welcome = chatHistory.querySelector(".welcome-card");
        if (welcome) {
            welcome.remove();
        }

        const msgDiv = document.createElement("div");
        msgDiv.className = `chat-message ${isUser ? 'user' : 'system'}`;

        const senderDiv = document.createElement("div");
        senderDiv.className = "msg-sender";
        senderDiv.textContent = sender;

        const bubbleDiv = document.createElement("div");
        bubbleDiv.className = "msg-bubble";
        bubbleDiv.innerHTML = contentHTML;

        msgDiv.appendChild(senderDiv);
        msgDiv.appendChild(bubbleDiv);

        chatHistory.appendChild(msgDiv);
        scrollToBottom();
        return msgDiv;
    }

    function showTypingIndicator() {
        const indicator = document.createElement("div");
        indicator.id = "ai-typing-indicator";
        indicator.className = "chat-message system";
        indicator.innerHTML = `
            <div class="msg-sender">Gemini Compiler</div>
            <div class="msg-bubble loading-bubble">
                <span class="dot"></span>
                <span class="dot"></span>
                <span class="dot"></span>
            </div>
        `;
        chatHistory.appendChild(indicator);
        scrollToBottom();
    }

    function removeTypingIndicator() {
        const indicator = document.getElementById("ai-typing-indicator");
        if (indicator) indicator.remove();
    }

    function scrollToBottom() {
        chatHistory.scrollTop = chatHistory.scrollHeight;
    }

    // Query Submission Handler
    async function handleQuerySubmit(e) {
        e.preventDefault();
        const queryText = naturalQueryInput.value.trim();
        if (!queryText) return;

        // Verify API Key exists before calling backend
        if (!geminiApiKey && !sessionStorage.getItem("gemini_api_key")) {
            openSettings();
            showModalFeedback("Gemini API Key is required. Please paste it here to continue.", "error");
            return;
        }

        // Add user query to chat feed
        createMessageBubble("User", queryText, true);
        naturalQueryInput.value = "";
        
        // Show AI compilation loader
        showTypingIndicator();

        try {
            const response = await fetch("/api/query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    natural_query: queryText,
                    api_key: geminiApiKey
                })
            });

            removeTypingIndicator();

            if (!response.ok) {
                const errorData = await response.json();
                renderErrorMessage(errorData.detail || "Query translation failed.");
                return;
            }

            const data = await response.json();
            renderResponse(data, queryText);

        } catch (error) {
            removeTypingIndicator();
            renderErrorMessage("Failed to establish server connection. Verify Python server is running.");
        }
    }

    // Sandbox Custom SQL Execution
    async function runCustomSql() {
        const rawSql = rawSqlEditor.value.trim();
        if (!rawSql) return;

        // Print query details in chat log
        createMessageBubble("User (Sandbox)", `Executing custom SQL query:\n<pre style="margin-top:0.4rem; font-family:var(--font-mono); font-size:0.8rem; background:rgba(0,0,0,0.2); padding:0.5rem; border-radius:4px; color:#cbd5e1;">${rawSql}</pre>`, true);
        
        // Hide editor and focus results
        sqlSandbox.classList.add("hidden");
        showTypingIndicator();

        try {
            const response = await fetch("/api/run-sql", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ sql: rawSql })
            });

            removeTypingIndicator();
            const data = await response.json();

            if (data.success) {
                // Render as system result
                let resultsHTML = `
                    <p style="font-weight: 600; color: var(--success);"><i class="fa-solid fa-circle-check"></i> Custom SQL Query Executed Successfully!</p>
                `;

                resultsHTML += renderTableMarkup(data.columns, data.data, data.row_count);
                createMessageBubble("SQLite Engine", resultsHTML);
            } else {
                let errorHTML = `
                    <div class="alert-box error">
                        <i class="fa-solid fa-triangle-exclamation"></i>
                        <div>
                            <h4 style="font-weight:700; margin-bottom:0.15rem;">SQL Execution Error</h4>
                            <p style="font-size:0.78rem;">${data.error}</p>
                        </div>
                    </div>
                `;
                createMessageBubble("SQLite Engine", errorHTML);
            }

        } catch (error) {
            removeTypingIndicator();
            renderErrorMessage("Error running custom SQL statement. Connection timed out.");
        }
    }

    // Response Renderer
    function renderResponse(payload, naturalQuery) {
        let contentHTML = "";

        if (payload.success) {
            // Success Header
            contentHTML += `
                <p style="font-weight:600; color:var(--success);"><i class="fa-solid fa-circle-check"></i> Query Compiled & Executed!</p>
            `;

            // Compiled SQL Section with copy & sandbox actions
            const sqlEscaped = escapeHTML(payload.sql);
            const sqlId = "sql-" + Math.random().toString(36).substr(2, 9);
            
            contentHTML += `
                <div class="msg-sql-container">
                    <div class="sql-header">
                        <span>SQL COMPILER</span>
                        <div class="sql-header-actions">
                            <button class="sql-btn btn-copy" data-target="${sqlId}">
                                <i class="fa-regular fa-copy"></i> Copy
                            </button>
                            <button class="sql-btn btn-sandbox" data-sql="${encodeURIComponent(payload.sql)}">
                                <i class="fa-solid fa-terminal"></i> Sandbox
                            </button>
                        </div>
                    </div>
                    <pre><code id="${sqlId}">${sqlEscaped}</code></pre>
                </div>
            `;

            // Results Table Section
            contentHTML += renderTableMarkup(payload.columns, payload.data, payload.row_count);

        } else {
            // Generation succeeded, but database execution failed (syntax issues, invalid joins, etc.)
            contentHTML += `
                <p style="font-weight:600; color:var(--warning);"><i class="fa-solid fa-circle-exclamation"></i> Query generated, but execution failed.</p>
            `;

            const sqlEscaped = escapeHTML(payload.sql);
            contentHTML += `
                <div class="msg-sql-container">
                    <div class="sql-header">
                        <span>SQL COMPILER (Failed Statement)</span>
                    </div>
                    <pre><code>${sqlEscaped}</code></pre>
                </div>
                
                <div class="alert-box error">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    <div>
                        <h4 style="font-weight:700; margin-bottom:0.15rem;">SQLite Engine Error</h4>
                        <p style="font-size:0.78rem;">${payload.error}</p>
                    </div>
                </div>
            `;
        }

        const msgBubble = createMessageBubble("Gemini Compiler", contentHTML);

        // Bind dynamic buttons on newly created message
        bindMessageActions(msgBubble);
    }

    function renderTableMarkup(columns, data, rowCount) {
        if (!columns || columns.length === 0) {
            return `
                <div class="alert-box info" style="margin-top: 0.8rem;">
                    <i class="fa-solid fa-circle-info"></i>
                    <div>
                        <p>Query executed successfully, but returned no rows or column structure (e.g. empty set).</p>
                    </div>
                </div>
            `;
        }

        let tableHTML = `
            <div class="msg-table-container">
                <div class="table-header-info">
                    <span class="table-label"><i class="fa-solid fa-table-list"></i> Query Output</span>
                    <span class="row-count-badge">${rowCount} rows matching</span>
                </div>
                <div class="table-scroll-wrapper">
                    <table class="data-results-table">
                        <thead>
                            <tr>
                                ${columns.map(col => `<th>${escapeHTML(col)}</th>`).join("")}
                            </tr>
                        </thead>
                        <tbody>
        `;

        if (data.length === 0) {
            tableHTML += `
                <tr>
                    <td colspan="${columns.length}" style="text-align: center; color: var(--text-muted); padding: 1.5rem 0;">
                        No records found in database.
                    </td>
                </tr>
            `;
        } else {
            data.forEach(row => {
                tableHTML += "<tr>";
                columns.forEach(col => {
                    const cellVal = row[col];
                    // Format null, boolean, or numbers beautifully
                    let formattedVal = "";
                    if (cellVal === null || cellVal === undefined) {
                        formattedVal = `<span style="color: var(--text-muted); font-style: italic;">NULL</span>`;
                    } else if (typeof cellVal === "number") {
                        // Format currency if it looks like salary or budget
                        if (col.toLowerCase().includes("salary") || col.toLowerCase().includes("budget")) {
                            formattedVal = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cellVal);
                        } else {
                            formattedVal = cellVal;
                        }
                    } else {
                        formattedVal = escapeHTML(String(cellVal));
                    }

                    tableHTML += `<td>${formattedVal}</td>`;
                });
                tableHTML += "</tr>";
            });
        }

        tableHTML += `
                        </tbody>
                    </table>
                </div>
            </div>
        `;

        return tableHTML;
    }

    function renderErrorMessage(errorMsg) {
        const errorHTML = `
            <div class="alert-box error">
                <i class="fa-solid fa-circle-xmark"></i>
                <div>
                    <h4 style="font-weight:700; margin-bottom:0.15rem;">Request Exception</h4>
                    <p style="font-size:0.78rem;">${errorMsg}</p>
                </div>
            </div>
        `;
        createMessageBubble("System Diagnostics", errorHTML);
    }

    // Actions within Message Bubbles
    function bindMessageActions(container) {
        // Bind Copy Button
        const copyBtn = container.querySelector(".btn-copy");
        if (copyBtn) {
            copyBtn.addEventListener("click", () => {
                const targetId = copyBtn.getAttribute("data-target");
                const sqlCode = document.getElementById(targetId).textContent;
                
                navigator.clipboard.writeText(sqlCode).then(() => {
                    copyBtn.innerHTML = '<i class="fa-solid fa-check" style="color: var(--success);"></i> Copied!';
                    setTimeout(() => {
                        copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy';
                    }, 2000);
                });
            });
        }

        // Bind Sandbox Button
        const sandboxBtn = container.querySelector(".btn-sandbox");
        if (sandboxBtn) {
            sandboxBtn.addEventListener("click", () => {
                const sqlText = decodeURIComponent(sandboxBtn.getAttribute("data-sql"));
                rawSqlEditor.value = sqlText;
                
                // Open Sandbox
                sqlSandbox.classList.remove("hidden");
                rawSqlEditor.focus();
                
                // Add a subtle flash animation on sandbox
                sqlSandbox.style.borderColor = "var(--accent-indigo)";
                sqlSandbox.style.boxShadow = "var(--glow-effect)";
                setTimeout(() => {
                    sqlSandbox.style.borderColor = "";
                    sqlSandbox.style.boxShadow = "";
                }, 800);
            });
        }
    }

    // Helper functions
    function escapeHTML(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
