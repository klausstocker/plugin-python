try {
    $ = jQuery;
} catch (e) { }

const CPP_SCRIPT_COMMIT_HASH = "c70dad38cc61";


// Keep answer ownership on the field: LeTTo may reuse it between previews.
function bindCppAnswer(container, tagName, defaultCode, active) {
    let field = null;
    for (let scope = container; scope; scope = scope.parentElement) {
        const matches = scope.getElementsByClassName(tagName + "_inp");
        if (matches.length === 1) { field = matches[0]; break; }
        if (matches.length > 1) break; // Never pick another question's first field.
    }
    const key = JSON.stringify(["Cpp", tagName, defaultCode]);
    const previous = field?._pluginCodeAnswer;
    // A changed server value is authoritative, including on a reused field.
    const stale = previous && previous.key !== key && field.value === previous.value;
    const initial = !field || stale ? defaultCode
        : field.value || (previous?.key === key ? "" : defaultCode);
    const owner = {key, value: initial};
    if (active && field) {
        field._pluginCodeAnswer = owner;
        field.value = initial;
    }
    return {
        initial,
        set(value) {
            if (active && field && container.isConnected && field.isConnected
                    && field._pluginCodeAnswer === owner) {
                field.value = value;
                owner.value = value;
            }
        }
    };
}
function initPluginCpp(dtoString, active) {
    const dto = JSON.parse(dtoString || "{}");
    const dtoParams = (dto.params && typeof dto.params === "object")
        ? dto.params
        : (dto.pluginDto && dto.pluginDto.params && typeof dto.pluginDto.params === "object" ? dto.pluginDto.params : {});
    let dtoData = {};
    try {
        if (dto.jsonData) {
            try {
                const decoded = new TextDecoder().decode(Uint8Array.from(atob(dto.jsonData), c => c.charCodeAt(0)));
                dtoData = JSON.parse(decoded);
            } catch (decodeError) {
                dtoData = JSON.parse(dto.jsonData);
            }
        } else {
            dtoData = {};
        }
    } catch (e) {
        dtoData = {};
    }


    const pluginContainer = document.getElementById(dto.tagName + "_div");
    // PrimeFaces can initialize a plugin after its question fragment was removed.
    if (!pluginContainer) return;
    const plugin = {
        name: dto.tagName,
        active: !!active,
        serviceBase: ((dto.pluginDto && dto.pluginDto.serviceBase) || dto.serviceBase || dtoParams.serviceBase || "/plugincpp").replace(/\/$/, "")
    };
    const pluginTokenPromise = plugin.active ? requestExecutionToken() : Promise.resolve("");

    const rootClass = `codeRunner_${plugin.name}`;
    const mainEditorId = `editor_${plugin.name}`;
    const outputId = `output_${plugin.name}`;
    const containerId = `container_${plugin.name}`;
    const splitterId = `splitter_${plugin.name}`;
    const mainPanelId = `mainPanel_${plugin.name}`;
    const outputPanelId = `outputPanel_${plugin.name}`;
    const toggleLayoutButtonId = `toggleLayout_${plugin.name}`;
    const buildInfoId = `buildInfo_${plugin.name}`;
    const formatButtonId = `formatButton_${plugin.name}`;
    let refreshFormat = () => {};
    const runButtonId = `runButton_${plugin.name}`;
    const compileButtonId = `compileButton_${plugin.name}`;
    const defaultRatio = 2 / 3;
    let orientation = "horizontal";
    let splitRatio = defaultRatio;
    let aceEditor = null;
    let editorContainer = null;

    const defaultMain = dtoData.indication ?? "// Write your C/C++ code here\n";
    const answer = bindCppAnswer(pluginContainer, dto.tagName, defaultMain, plugin.active);
    const initialMain = answer.initial;
    const files = dtoData.files || {};
    const evalConfig = dtoData.evalConfig || {};
    const enableRun = evalConfig.runAtTest !== false;
    const enableCompile = evalConfig.lintAtTest !== false;

    drawLayout();
    const themeRoot = pluginContainer.querySelector(".code-runner-root");
    const updateTheme = window.PluginEditorTheme?.bind(themeRoot, () => [aceEditor]) || (() => {});
    editorContainer = pluginContainer.querySelector(".editor-box");
    if (!editorContainer) return;
    ensureStyles();
    setupEditors(initialMain);
    bindActions();
    setupBuildInfo();

    function drawLayout() {
        pluginContainer.querySelectorAll(":scope > .code-runner-root").forEach(element => element.remove());

        pluginContainer.insertAdjacentHTML("beforeend", `
            <div class="${escapeHtmlAttr(rootClass)} code-runner-root" data-service-base="${escapeHtmlAttr(plugin.serviceBase)}" style="--plugin-output-background: white; --plugin-output-color: black;">
                <div class="container horizontal" id="${containerId}">
                    <div class="panel panel-main" id="${mainPanelId}">
                        <div class="file-info main-header">
                            <span>${dtoData.language === "c" ? "answer.c" : "answer.cpp"}</span>
                            <span class="header-actions">
                                ${plugin.active ? `<button class="layout-toggle-button" data-reset-code type="button" title="Aufgabe neu starten" aria-label="Aufgabe neu starten" disabled>&#8634;</button>` : ""}
                                <button class="layout-toggle-button" id="${toggleLayoutButtonId}" type="button" title="Toggle layout">⇅</button>
                                <span id="${buildInfoId}" class="build-info-help" title="Script build: ${escapeHtmlAttr(CPP_SCRIPT_COMMIT_HASH)}
Server build: loading...">?</span>
                            </span>
                        </div>
                        <div id="${escapeHtmlAttr(mainEditorId)}" class="editor-box"></div>
                    </div>
                    <div class="splitter" id="${splitterId}" role="separator" aria-label="Resize panels"></div>
                    <div class="panel panel-output" id="${outputPanelId}">
                        <div class="file-info output-header">output</div>
                        <div id="${outputId}" class="output-box"></div>
                    </div>
                </div>

                <div class="height-resizer" data-height-resizer role="separator" tabindex="0"
                    aria-label="Editorhöhe ändern" aria-orientation="horizontal"
                    aria-valuemin="240" aria-valuenow="340"
                    title="Ziehen oder Pfeiltasten verwenden, um die Editorhöhe zu ändern"></div>

                <div class="btn-container">
                    ${plugin.active ? `<button class="black-button" id="${formatButtonId}" type="button" title="Format code" disabled>Format Code</button>` : ""}
                    ${plugin.active && enableCompile ? `<button class="black-button" id="${compileButtonId}" type="button">Compile Code</button>` : ""}
                    ${plugin.active && enableRun ? `<button class="black-button" id="${runButtonId}" type="button">Run Code</button>` : ""}
                </div>
            </div>
        `);
    }

    function ensureStyles() {
        const styleId = "plugincpp-code-runner-style";
        if (document.getElementById(styleId)) return;

        const style = document.createElement("style");
        style.id = styleId;
        style.textContent = `
            .code-runner-root .black-button {
                color: black;
                background-color: #f0f0f0;
                padding: 10px 20px;
                text-align: center;
                text-decoration: none;
                display: inline-flex;
                align-items: center;
                font-size: 14px;
                font-weight: bold;
                margin: 4px 8px 4px 0;
                cursor: pointer;
                border-radius: 5px;
                border: 1px solid #b8b8b8;
                transition: background-color 0.3s ease, color 0.3s ease;
            }
            .code-runner-root .black-button:active {
                background-color: #333333;
                color: #ffffff;
                transform: scale(0.98);
            }
            .code-runner-root .black-button:disabled {
                opacity: 0.5;
                cursor: not-allowed;
            }
            .code-runner-root .file-info {
                padding: 10px;
                background-color: #f0f0f0;
                font-size: 16px;
                font-weight: bold;
                border-bottom: 1px solid #ccc;
                font-family: monospace;
            }
            .code-runner-root .header-row {
                display: flex;
                align-items: center;
                justify-content: space-between;
            }
            .code-runner-root .header-actions {
                display: inline-flex;
                align-items: center;
                gap: 6px;
            }
            .code-runner-root .layout-toggle-button {
                margin: 0;
                min-width: 36px;
                height: 32px;
                border: 1px solid #b8b8b8;
                border-radius: 4px;
                background-color: #f0f0f0;
                cursor: pointer;
                font-size: 16px;
                line-height: 1;
            }
            .code-runner-root .build-info-help {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 18px;
                height: 18px;
                border: 1px solid #888;
                border-radius: 50%;
                background: #f7f7f7;
                color: #444;
                font-family: sans-serif;
                font-size: 12px;
                font-weight: 700;
                cursor: help;
                line-height: 1;
            }
            .code-runner-root .build-info-help.build-mismatch {
                border-color: #d00;
                background: #fff0f0;
                color: #d00;
            }
            .code-runner-root .container {
                display: flex;
                height: 340px;
                min-height: 240px;
            }
            .code-runner-root .height-resizer {
                display: flex;
                align-items: center;
                justify-content: center;
                height: 16px;
                cursor: ns-resize;
                touch-action: none;
                user-select: none;
            }
            .code-runner-root .height-resizer::before {
                content: "";
                width: 48px;
                border-top: 4px solid #888;
                border-radius: 2px;
            }
            .code-runner-root .height-resizer:focus-visible {
                outline: 2px solid #2674c8;
                outline-offset: -2px;
            }
            .code-runner-root .container.vertical {
                flex-direction: column;
            }
            .code-runner-root .panel {
                min-width: 120px;
                min-height: 80px;
                overflow: hidden;
            }
            .code-runner-root .panel-main {
                display: flex;
                flex-direction: column;
                border: 1px solid #d0d0d0;
            }
            .code-runner-root .main-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
            }
            .code-runner-root .editor-box {
                flex: 1;
                font-size: 16px;
                font-family: monospace;
                border-top: none;
            }
            .code-runner-root .panel-output {
                display: flex;
                flex-direction: column;
                border: 1px solid #d0d0d0;
            }
            .code-runner-root .output-header {
                border-bottom: 1px solid #ccc;
            }
            .code-runner-root .output-box {
                height: 100%;
                width: 100%;
                flex: 1;
                font-size: 16px;
                font-family: monospace;
            }
            .code-runner-root .output-box {
                background-color: var(--plugin-output-background, white);
                color: var(--plugin-output-color, black);
                overflow-y: auto;
                padding: 8px;
                white-space: pre-wrap;
                box-sizing: border-box;
            }
            .code-runner-root .splitter {
                background-color: #d0d0d0;
                flex: 0 0 8px;
            }
            .code-runner-root .container.horizontal .splitter {
                cursor: col-resize;
            }
            .code-runner-root .container.vertical .splitter {
                cursor: row-resize;
            }
            .code-runner-root .btn-container {
                margin-top: 8px;
                display: flex;
                align-items: center;
                flex-wrap: wrap;
            }
        `;
        document.head.appendChild(style);
    }

    function ensureAceLoaded() {
        const aceBase = `${plugin.serviceBase}/static/ace/1.44.0`;
        const configureAce = () => {
            if (!window.ace) return false;
            for (const key of ["basePath", "modePath", "themePath", "workerPath"]) {
                window.ace.config.set(key, aceBase);
            }
            return true;
        };
        if (window.ace) return Promise.resolve(configureAce());
        // Multiple questions and both plugins share one Ace runtime.
        if (!window.pluginAceLoadPromise) {
            window.pluginAceLoadPromise = new Promise((resolve) => {
                const script = document.createElement("script");
                script.src = `${aceBase}/ace.js`;
                script.onload = () => resolve(configureAce());
                script.onerror = () => {
                    window.pluginAceLoadPromise = null;
                    script.remove();
                    resolve(false);
                };
                document.head.appendChild(script);
            });
        }
        return window.pluginAceLoadPromise;
    }

    async function setupEditors(initialMainCode) {
        const aceAvailable = await ensureAceLoaded();
        if (!editorContainer.isConnected) return;
        if (!aceAvailable || !window.ace) {
            fallbackTextareas(initialMainCode);
            return;
        }

        const editor = ace.edit(editorContainer);
        aceEditor = editor;
        editor.setTheme("ace/theme/chrome");
        updateTheme();
        editor.session.setMode("ace/mode/c_cpp");
        editor.getSession().setValue(initialMainCode);
        editor.setReadOnly(!plugin.active);

        if (plugin.active) {
            editor.session.on("change", function () {
                // Persist only after an editor change, not while rendering fallback/indication text.
                answer.set(editor.getValue());
            });
        }

        plugin.getMainCode = () => editor.getValue();
        pluginContainer.querySelector('[data-reset-code]')?.removeAttribute('disabled');
        refreshFormat();
    }

    function fallbackTextareas(initialMainCode) {
        const mainEl = editorContainer;
        mainEl.innerHTML = `<textarea style="width:100%;height:100%;box-sizing:border-box;">${escapeHtml(initialMainCode)}</textarea>`;

        const mainTextArea = mainEl.querySelector("textarea");
        mainTextArea.readOnly = !plugin.active;
        if (plugin.active) {
            mainTextArea.addEventListener("input", () => {
                // Persist only after student input in the fallback textarea.
                answer.set(mainTextArea.value);
            });
        }
        plugin.getMainCode = () => mainTextArea.value;
        pluginContainer.querySelector('[data-reset-code]')?.removeAttribute('disabled');
        refreshFormat();
    }

    async function setupFormatting() {
        const button = document.getElementById(formatButtonId);
        if (!button) return;
        try {
            const { bindFormatButton } = await import(`${plugin.serviceBase}/static/formatting/client.js`);
            if (!button.isConnected) return;
            refreshFormat = bindFormatButton({
                button,
                output: document.getElementById(outputId),
                requestFormat: async (code, filename) => {
                    const response = await fetch(`${plugin.serviceBase}/format`, {
                        method: "POST", headers: await buildHeaders(), credentials: "include",
                        body: JSON.stringify({ code, filename, questionConfigDto: { formatterConfig: dtoData.formatterConfig || "" } })
                    });
                    const data = await readExecutionResponse(response);
                    if (typeof data.code !== "string") throw new Error("Die Formatierung ist derzeit nicht möglich.");
                    return data.code;
                },
                getTarget: () => {
                    const textarea = editorContainer.querySelector("textarea");
                    return aceEditor || textarea ? { editor: aceEditor, textarea, filename: (dtoData.language === "c" ? "main.c" : "main.cpp") } : null;
                },
                onChange: () => answer.set(plugin.getMainCode())
            });
        } catch (error) {
            button.title = "Die Formatierung ist derzeit nicht verfügbar.";
        }
    }

    function bindActions() {
        setupReset();
        setupFormatting();
        const stopEnterPropagation = (event) => {
            if (event.key === "Enter" || event.keyCode === 13) {
                // Keep Enter inside Ace/the fallback textarea without cancelling newlines.
                event.stopPropagation();
            }
        };
        // Bubble phase lets the editor handle the key before blocking LeTTo's handlers.
        for (const eventType of ["keydown", "keypress", "keyup"]) {
            editorContainer.addEventListener(eventType, stopEnterPropagation);
        }

        setupLayoutControls();
        const out = document.getElementById(outputId);

        bindRequest(runButtonId, "/run", () => ({ code: plugin.getMainCode ? plugin.getMainCode() : "", questionConfigDto: { files: files, language: dtoData.language || "cpp", compilerFlags: dtoData.compilerFlags || "", cpuTime: dtoData.cpuTime || 5 } }), out);
        bindRequest(compileButtonId, "/compile", () => ({ code: plugin.getMainCode ? plugin.getMainCode() : "", questionConfigDto: { files: files, language: dtoData.language || "cpp", compilerFlags: dtoData.compilerFlags || "", cpuTime: dtoData.cpuTime || 5 } }), out);
    }

    function setupReset() {
        const button = pluginContainer.querySelector('[data-reset-code]');
        if (!button) return;
        const dialog = document.createElement('dialog');
        dialog.setAttribute('aria-label', 'Aufgabe neu starten');
        dialog.innerHTML = `<p>Code auf den ursprünglichen Angabetext zurücksetzen? Deine Änderungen gehen dabei verloren.</p>
            <button type="button" data-reset-no autofocus>Nein</button>
            <button type="button" data-reset-yes>Ja</button>`;
        pluginContainer.querySelector('.code-runner-root').appendChild(dialog);
        button.addEventListener('click', () => dialog.showModal());
        dialog.querySelector('[data-reset-no]').addEventListener('click', () => dialog.close());
        dialog.querySelector('[data-reset-yes]').addEventListener('click', () => {
            if (aceEditor) aceEditor.setValue(defaultMain, -1);
            else editorContainer.querySelector('textarea').value = defaultMain;
            answer.set(defaultMain);
            refreshFormat();
            dialog.close();
            if (aceEditor) aceEditor.focus();
            else editorContainer.querySelector('textarea').focus();
        });
    }

    async function setupBuildInfo() {
        const buildInfo = document.getElementById(buildInfoId);
        if (!buildInfo) return;

        const scriptHash = CPP_SCRIPT_COMMIT_HASH || "unknown";
        buildInfo.title = `Script build: ${scriptHash}
Server build: loading...`;

        try {
            const response = await fetch(plugin.serviceBase + "/buildhash", {
                method: "GET",
                headers: await buildAuthHeaders(),
                credentials: "include"
            });
            if (!response.ok) throw new Error("Build hash request failed");

            const body = await response.json();
            const serverHash = body && body.commitHash ? String(body.commitHash) : "unknown";
            const mismatch = serverHash !== scriptHash;
            buildInfo.title = `Script build: ${scriptHash}
Server build: ${serverHash}`;
            buildInfo.classList.toggle("build-mismatch", mismatch);
        } catch (e) {
            buildInfo.title = `Script build: ${scriptHash}
Server build: unavailable`;
            buildInfo.classList.add("build-mismatch");
        }
    }

    function setupLayoutControls() {
        const container = document.getElementById(containerId);
        const mainPanel = document.getElementById(mainPanelId);
        const outputPanel = document.getElementById(outputPanelId);
        const splitter = document.getElementById(splitterId);
        const toggleBtn = document.getElementById(toggleLayoutButtonId);
        if (!container || !mainPanel || !outputPanel || !splitter || !toggleBtn) return;

        applyLayout();

        const heightResizer = pluginContainer.querySelector('[data-height-resizer]');
        let heightDrag = null;
        const setHeight = (height) => {
            const nextHeight = Math.max(240, Math.round(height));
            container.style.height = `${nextHeight}px`;
            heightResizer.setAttribute('aria-valuenow', String(nextHeight));
            aceEditor?.resize();
        };
        heightResizer.addEventListener('pointerdown', (event) => {
            if (event.button !== 0 || heightDrag) return;
            event.preventDefault();
            heightResizer.focus();
            heightResizer.setPointerCapture(event.pointerId);
            heightDrag = {
                pointerId: event.pointerId,
                startY: event.clientY,
                startHeight: container.getBoundingClientRect().height
            };
        });
        heightResizer.addEventListener('pointermove', (event) => {
            if (heightDrag?.pointerId !== event.pointerId) return;
            setHeight(heightDrag.startHeight + event.clientY - heightDrag.startY);
        });
        const endHeightDrag = (event) => {
            if (heightDrag?.pointerId !== event.pointerId) return;
            heightDrag = null;
            if (heightResizer.hasPointerCapture(event.pointerId)) {
                heightResizer.releasePointerCapture(event.pointerId);
            }
        };
        for (const eventType of ['pointerup', 'pointercancel', 'lostpointercapture']) {
            heightResizer.addEventListener(eventType, endHeightDrag);
        }
        heightResizer.addEventListener('keydown', (event) => {
            if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
            event.preventDefault();
            event.stopPropagation();
            const step = event.shiftKey ? 50 : 10;
            setHeight(container.getBoundingClientRect().height + (event.key === 'ArrowDown' ? step : -step));
        });

        toggleBtn.addEventListener("click", () => {
            orientation = orientation === "horizontal" ? "vertical" : "horizontal";
            applyLayout();
        });

        splitter.addEventListener("mousedown", (event) => {
            event.preventDefault();
            const onMove = (moveEvent) => {
                const rect = container.getBoundingClientRect();
                if (orientation === "horizontal") {
                    const raw = (moveEvent.clientX - rect.left) / rect.width;
                    splitRatio = clampRatio(raw);
                } else {
                    const raw = (moveEvent.clientY - rect.top) / rect.height;
                    splitRatio = clampRatio(raw);
                }
                applyLayout();
            };
            const onUp = () => {
                document.removeEventListener("mousemove", onMove);
                document.removeEventListener("mouseup", onUp);
            };
            document.addEventListener("mousemove", onMove);
            document.addEventListener("mouseup", onUp);
        });

        function applyLayout() {
            const isHorizontal = orientation === "horizontal";
            container.classList.toggle("horizontal", isHorizontal);
            container.classList.toggle("vertical", !isHorizontal);
            toggleBtn.textContent = isHorizontal ? "⇅" : "⇄";
            toggleBtn.title = isHorizontal ? "Switch to vertical layout" : "Switch to horizontal layout";

            mainPanel.style.flex = `${splitRatio} 1 0`;
            outputPanel.style.flex = `${1 - splitRatio} 1 0`;

            if (aceEditor && typeof aceEditor.resize === "function") {
                aceEditor.resize();
            }
        }
    }

    function clampRatio(ratio) {
        return Math.min(0.85, Math.max(0.15, ratio || defaultRatio));
    }

    function bindRequest(buttonId, endpoint, bodyBuilder, targetEl) {
        const btn = document.getElementById(buttonId);
        if (!btn) return;

        btn.addEventListener("click", async function () {
            const payload = bodyBuilder();
            const originalText = btn.textContent;
            btn.disabled = true;
            btn.textContent = "Working...";
            try {
                const res = await fetch(plugin.serviceBase + endpoint, {
                    method: "POST",
                    headers: await buildHeaders(),
                    credentials: "include",
                    body: JSON.stringify(payload)
                });
                const data = await readExecutionResponse(res);
                targetEl.textContent = typeof data.output === "string" ? data.output : "Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.";
                if (data.location) {
                    const message = targetEl.firstChild;
                    import(`${plugin.serviceBase}/static/shared/diagnostic-navigation.js`)
                        .then(({ appendDiagnosticLocation }) => {
                            if (targetEl.isConnected && targetEl.firstChild === message) {
                                appendDiagnosticLocation(targetEl, data.location, payload.code,
                                    () => ({ editor: aceEditor, textarea: editorContainer.querySelector("textarea") }));
                            }
                        }).catch(() => {}); // The original diagnostic remains visible.
                }
            } catch (error) {
                targetEl.textContent = error.publicMessage || "Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.";
            } finally {
                btn.disabled = !plugin.active;
                btn.textContent = originalText;
            }
        });
    }

    function escapeHtml(s) {
        return String(s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
    }

    function escapeHtmlAttr(s) {
        return String(s)
            .replace(/&/g, "&amp;")
            .replace(/"/g, "&quot;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
    }

    async function readExecutionResponse(response) {
        const text = await response.text();
        let data;
        try {
            data = JSON.parse(text);
        } catch (_) {
            throw new Error("Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.");
        }
        if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.");
        if (!response.ok) {
            const error = new Error(typeof data.output === "string" ? data.output : "Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.");
            error.publicMessage = error.message;
            throw error;
        }
        return data;
    }

    async function requestExecutionToken() {
        try {
            const response = await fetch(plugin.serviceBase + "/exectoken", {
                method: "GET",
                credentials: "include"
            });
            if (!response.ok) throw new Error("Execution token request failed");
            const body = await response.json();
            return body && body.token ? String(body.token) : "";
        } catch (e) {
            return "";
        }
    }

    async function buildAuthHeaders() {
        const headers = {};
        const token = await pluginTokenPromise;
        if (token) {
            headers["Authorization"] = "Bearer " + token;
        }
        return headers;
    }

    async function buildHeaders() {
        return { "Content-Type": "application/json", ...(await buildAuthHeaders()) };
    }
}
