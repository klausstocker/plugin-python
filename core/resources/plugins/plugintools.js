
function drawCanvas(plugin) {
    let clsName = "." + plugin.canvas;
    if ($(clsName).length>0)
        $(clsName).remove();

    if ($(clsName).length==0)
        $(plugin.divName).append( `       
            <div class="${plugin.canvas}" >
                <canvas class="${plugin.canvasLine} lettoimage" id="${plugin.canvasLine}"></canvas>
            </div>`
        );
}

/**
 * Je Plugin (plugin.name): Grafik wurde mit dem Button links oben vergrößert. Standard ist die kleinere
 * Darstellung. Der Zustand bleibt beim Neuaufbau der Frage (zB nach dem Prüfen) erhalten.
 */
var pluginImageLarge = {};

/**
 * Button links oben im Plugin: zwischen kleiner (Standard) und großer Darstellung umschalten
 * @param smallProzent  Bildbreite in Prozent für die kleine Darstellung
 */
function togglePluginImageSize(plugin, dto, smallProzent) {
    pluginImageLarge[plugin.name] = !pluginImageLarge[plugin.name];
    imagescale(plugin, dto, smallProzent);
}

/**
 * Bestimmt die Darstellungsgröße des Plugins:<br>
 * klein (Standard): scaleprozent der Containerbreite, aber nicht über die Originalgröße (mindestens 500px),
 * sonst wirkt die Grafik gezoomt und unscharf<br>
 * groß (Button links oben): volle Containerbreite
 */
function imagescale(plugin, dto, scaleprozent) {
    if (!scaleprozent || (!scaleprozent>1)) scaleprozent=100;
    const large = !!pluginImageLarge[plugin.name];
    if (large) scaleprozent = 100;
    try {
        plugin.iw = $(plugin.divName).innerWidth();
    } catch (e) { }
    if (!plugin.iw) plugin.iw=500;
    try {
        let iw1 = $(window).innerwidth();
        if (iw1!=null && iw1>0 && iw1<plugin.iw) plugin.iw = iw1;
    } catch (e) { }
    try {
        let iw2 = document.getElementById('questionForm').clientWidth;
        if (iw2!=null && iw2>0 && iw2<plugin.iw) plugin.iw = iw2;
    } catch (e) { }
    let iw = plugin.iw;
    if (iw<300) iw=300;
    plugin.scaleprozent = scaleprozent;
    plugin.scale  =  iw/dto.width*scaleprozent*0.01;
    if (!large) {
        // Kleine Darstellung: nicht über die Originalgröße (mindestens 500px) vergrößern
        const maxWidth = Math.max(dto.width || 0, 500);
        if (dto.width && dto.width * plugin.scale > maxWidth) plugin.scale = maxWidth / dto.width;
    }
    plugin.width  = dto.width  * plugin.scale;
    plugin.height = dto.height * plugin.scale;
    try {
        document.getElementById(plugin.canvasLine).setAttribute("width", plugin.width + "px");
        document.getElementById(plugin.canvasLine).setAttribute("height", plugin.height + "px");
    } catch (e) {

    }
}

function drawLine(ctx, x1, y1, x2, y2, width) {
    ctx.beginPath();
    ctx.moveTo(x1 , y1);
    ctx.lineTo(x2, y2);
    ctx.lineWidth = width;
    ctx.stroke();
}

function drawText(ctx, x, y, text) {
    ctx.font = '48px serif';
    ctx.lineWidth = 1;
    ctx.fillText(text, x, y);
}

function drawTextCS(ctx, x, y, text, size, color, hcenter, vcenter) {
    let oldfont = ctx.font;
    let oldfillstyle = ctx.fillStyle;
    ctx.font = size+'px serif';
    let tw = ctx.measureText(text).width;
    let th = size*0.7;
    if (hcenter) x-=tw/2;
    if (vcenter) y+=th/2;
    ctx.fillStyle = color;
    ctx.fillText(text, x,y);
    ctx.font = oldfont;
    ctx.fillStyle = oldfillstyle;
}

function drawZoomIcon(ctx, x, y, size) {
    let a=size/5.0;
    ctx.fillStyle = "lightgray";
    ctx.strokeStyle="black";
    ctx.fillRect(x,y,size,size);
    let w = size/10.0
    ctx.lineWidth = w;
    drawLine(ctx,x+a,y+a,x+a,y+2*a,w);
    drawLine(ctx,x+a,y+a,x+2*a,y+a,w);
    drawLine(ctx,x+4*a,y+a,x+4*a,y+2*a,w);
    drawLine(ctx,x+4*a,y+a,x+3*a,y+a,w);
    drawLine(ctx,x+a,y+4*a,x+a,y+3*a,w);
    drawLine(ctx,x+a,y+4*a,x+2*a,y+4*a,w);
    drawLine(ctx,x+4*a,y+4*a,x+4*a,y+3*a,w);
    drawLine(ctx,x+4*a,y+4*a,x+3*a,y+4*a,w);
}

function drawResetIcon(ctx, x, y, size) {
    let a=size/5.0;
    ctx.fillStyle = "lightgray";
    ctx.strokeStyle="black";
    ctx.fillRect(x,y,size,size);
    let w = size/10.0
    ctx.lineWidth = w;
    drawLine(ctx,x+a,y+a,x+4*a,y+4*a,w);
    drawLine(ctx,x+a,y+4*a,x+4*a,y+a,w);
}

function drawLine(ctx,x1,y1,x2,y2,width,color) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.lineWidth = width;
    ctx.strokeStyle = color;
    ctx.stroke();
}

function drawArrow(ctx,x1,y1,x2,y2,width,color) {
    let dy = y2-y1;
    let dx = x2-x1;
    let arg = Math.atan2(dy,dx);
    let abs = Math.sqrt(dx*dx+dy*dy);
    ctx.translate(x1,y1);
    ctx.rotate(arg);
    ctx.beginPath();
    ctx.moveTo(0,0);
    ctx.lineTo(abs, 0);
    ctx.lineWidth = width;
    ctx.strokeStyle = color;
    ctx.stroke();
    let w = width*2
    if (abs>w*3) {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(abs,0);
        ctx.lineTo(abs - 3 * w, w);
        ctx.lineTo(abs - 3 * w, -w);
        ctx.closePath();
        ctx.fill();
    }
    ctx.rotate(-arg);
    ctx.translate(-x1,-y1);
}

function drawCircle(ctx,mx,my,r,width,color) {
    ctx.beginPath();
    ctx.lineWidth = width;
    ctx.strokeStyle = color;
    ctx.arc(mx,my,r,0,2*Math.PI);
    ctx.stroke();
}

function drawRect(ctx,x,y,w,h,width,color) {
    ctx.beginPath();
    ctx.lineWidth = width;
    ctx.strokeStyle = color;
    ctx.rect(x,y,w,h);
    ctx.stroke();
}

function fillRect(ctx,x,y,w,h,color) {
    ctx.beginPath();
    ctx.fillStyle = color;
    ctx.rect(x,y,w,h);
    ctx.fill();
}

function fillPolygon(ctx,x,y,anzahl,color) {
    ctx.beginPath();
    ctx.fillStyle = color;
    ctx.moveTo(x[0],y[0]);
    for (let i=1;i<anzahl;i++) {
        ctx.lineTo(x[i],y[i]);
    }
    ctx.closePath();
    ctx.fill();
}

function fillCircle(ctx,mx,my,r,color,transparency) {
    ctx.beginPath();
    ctx.fillStyle = color;
    ctx.arc(mx,my,r,0,2*Math.PI);
    let a = ctx.globalAlpha;
    if (transparency>=0)
        ctx.globalAlpha=transparency;
    ctx.fill();
    ctx.globalAlpha=a;
}

function openImageJS(imagepath) {
    var params = [
        { name : 'imgLink',  value : lnk }
    ];
    showImageDetail(params);
}

function vex(x,y) {
    if (x.length===2 && y.length===2) {
        return  x[0]*y[1]-x[1]*y[0];
    } else  if (x.length===3 && y.length===3) {
        return [x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]];
    } else return x*y;
}

function vin(x,y) {
    let e = 0;
    if (x.length=y.length) {
        for (let i=0;i<x.length;i++) {
            e += x[i]*y[i];
        }
        return e;
    }
}

function vabs(x) {
    let e=0;
    for (let i=0;i<x.length;i++) {
        e += x[i]*x[i];
    }
    return Math.sqrt(e);
}

function vneg(x) {
    let e=[];
    for (let i=0;i<x.length;i++) {
        e.push(-x[i]);
    }
    return e;
}

function vadd(x,y) {
    let e=[];
    for (let i=0;i<x.length;i++) {
        e.push(x[i]+y[i]);
    }
    return e;
}

function vsub(x,y) {
    return vadd(x,vneg(y));
}

function numberToString(number) {
    if (Math.abs(number)<1e-30) return "0.0";
    if (Math.abs(number)>1e5) return number.toExponential(4);
    if (Math.abs(number)<1e-2) return number.toExponential(4);
    if (Math.abs(number)>=1000) return number.toFixed(0);
    if (Math.abs(number)>=100) return number.toFixed(1);
    if (Math.abs(number)>=10) return number.toFixed(2);
    if (Math.abs(number)>=1) return number.toFixed(3);
    if (Math.abs(number)>=0.1) return number.toFixed(4);
    if (Math.abs(number)>=0.01) return number.toFixed(5);
    return number.toFixed(4);
}

function drawFadenkreuz(ctx,cx,cy,width,height,scale) {
    try {
        drawLine(ctx,0, cy, width, cy, 1/scale,"magenta");
        drawLine(ctx, cx, 0, cx, height, 1/scale,"magenta");

        ctx.font = '16px serif';
        let s = "(" + Math.trunc(cx) + "/" + Math.trunc(cy) + ")";
        let tw = ctx.measureText(s).width+8;
        let tws = tw/scale;
        let twh = 20/scale;
        let x = cx > width - tws ? cx - tws : cx + 2;
        let y = cy < twh ? cy + twh+4 : cy - 3;
        ctx.translate(x,y);
        ctx.transform(1/scale,0,0,1/scale,0,0);
        ctx.fillStyle = "white";
        ctx.fillRect(4,-20,tw,20);
        drawRect(ctx,4,-20,tw,20,1,"gray");
        ctx.fillStyle = "gray";
        ctx.fillText(s, 8, -5);
        ctx.transform(scale,0,0,scale,0,0);
        ctx.translate(-x,-y);
    } catch (e) {}
}

/**
 * Ersetzt alle Semikolons außerhalb von Anführungszeichen durch Zeilenumbrüche.
 * @param   str
 * @returns {string}
 */
function semicolonsToNewlinesOutsideQuotes(str) {
    let inQuotes = false;
    let out = "";
    for (let i = 0; i < str.length; i++) {
        const ch = str[i];
        const prev = i > 0 ? str[i - 1] : "";

        if (ch === '"' && prev !== '\\') { // nicht escaped
            inQuotes = !inQuotes;
            out += ch;
            continue;
        }

        out += (ch === ';' && !inQuotes) ? "\n" : ch;
    }
    return out;
}

/**
 * Ersetzt alle Zeilenumbrüche durch Semikolons.
 * @param   str
 * @returns {string}
 */
function newlinesToSemicolons(str) {
    return (str ?? "")
        .replace(/\r\n/g, "\n")
        .replace(/\r/g, "\n")
        .replace(/\n/g, ";");
}


/* ------------------------------------------------------------------------------------------------
 *  Umgebung der LeTTo-App für Plugins (window.LeTTo, gesetzt von PluginUmgebungService der App)
 *  Felder: theme, dunkel, kontrast, farben {text, hintergrund, primary, rahmen},
 *          pruefen, pruefenButtons, modus
 *  Bei jeder Änderung löst die App das Ereignis 'letto-umgebung' auf window aus.
 *  Außerhalb der App (z.B. main) fehlt window.LeTTo: dann liefern die Funktionen Standardwerte,
 *  pruefen ist dann null (unbekannt).
 * ------------------------------------------------------------------------------------------------ */

/** Aktuelle Umgebung der App (Design, Prüfen-Buttons) */
function lettoUmgebung() {
    const standard = {
        theme: 'default', dunkel: false, kontrast: false,
        farben: {text: '', hintergrund: '', primary: '', rahmen: ''},
        pruefen: null, pruefenButtons: [], modus: ''
    };
    try {
        if (window.LeTTo && typeof window.LeTTo === 'object') return Object.assign({}, standard, window.LeTTo);
    } catch (e) { }
    return standard;
}

/** Name des gewählten Designs (default, theme-soft-light, theme-soft-dark, theme-dark, theme-high-contrast) */
function lettoTheme() {
    return lettoUmgebung().theme;
}

/** true bei dunklem Design */
function lettoDunkel() {
    return lettoUmgebung().dunkel === true;
}

/** true, wenn zur aktuellen Frage ein Prüfen-Button angezeigt wird, null wenn unbekannt (außerhalb der App) */
function lettoPruefen() {
    return lettoUmgebung().pruefen;
}

/**
 * Funktion bei jeder Änderung der Umgebung (Design, Prüfen-Buttons) aufrufen
 * @param callback  Funktion mit der Umgebung als Parameter
 * @return Funktion zum Abmelden
 */
function lettoOnUmgebung(callback) {
    const f = (e) => { try { callback(e && e.detail ? e.detail : lettoUmgebung()); } catch (ex) { } };
    window.addEventListener('letto-umgebung', f);
    return () => window.removeEventListener('letto-umgebung', f);
}


// Shared client functions for the LeTTo programming editors.
var LeTToPluginClient = (() => {
    const resetIconPath = "M3 4V10H9 M3 10A9 9 0 1 1 4 17 M12 7V12L15 14";
    const resetIcon = `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"
        fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
        stroke-linejoin="round" pointer-events="none" style="vertical-align:middle">
        <path d="${resetIconPath}"/>
    </svg>`;
    const EXECUTION_ERROR = "Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.";

    function decodeJsonData(dto) {
        if (!dto?.jsonData) return {};
        try {
            return JSON.parse(new TextDecoder("utf-8").decode(Uint8Array.from(atob(dto.jsonData), c => c.charCodeAt(0))));
        } catch (_) {
            try { return JSON.parse(dto.jsonData); } catch (_) { return {}; }
        }
    }

    function serviceBase(fallback, ...candidates) {
        return (candidates.find(Boolean) || fallback).replace(/\/$/, "");
    }

    function namedDatasetVariables(value, requireName = false) {
        return Array.isArray(value)
            ? value.filter(item => item && typeof item.name === "string" && (!requireName || item.name))
            : [];
    }

    function parseJsonValue(value) {
        if (typeof value !== "string") return value;
        try { return JSON.parse(value); } catch (_) { return null; }
    }

    function datasetValue(result, text, normalizeNumber) {
        if (Object.prototype.hasOwnProperty.call(result, "d")) {
            return normalizeNumber(result.d);
        }
        const match = text.match(/^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)/);
        return match ? normalizeNumber(match[1]) : text;
    }

    function datasetTextUnit(text) {
        if (/^\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*$/.test(text)) return null;
        const quoted = text.match(/'([^']+)'/);
        if (quoted) return quoted[1];
        const suffix = text.match(/^\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*([^\s]+)\s*$/);
        return suffix ? suffix[1] : null;
    }

    function datasetUnitFromZe(unit) {
        // Numeric-only metadata is not a physical unit.
        return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(unit) ? "" : unit;
    }

    function configField() {
        return document.querySelector(".configform_config");
    }

    function writeConfigField(field, config) {
        field.value = JSON.stringify(config);
        field.dispatchEvent(new Event("input", { bubbles: true }));
        field.dispatchEvent(new Event("change", { bubbles: true }));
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

    function setupFileTab({ids, state, serviceBase, rest, saveConfig}) {
        const fileList = document.getElementById(ids.fileListId);
        const fileUpload = document.getElementById(ids.fileUploadId);
        let selectedFileName = "";

        function getFileInfo(name) {
            const value = state.files && state.files[name];
            if (value && typeof value === "object") return value;
            if (typeof value === "string") return { content: value, size: value.length };
            return {};
        }

        function createUniqueDisplayName(preferredName) {
            const cleanName = (preferredName || "uploaded-file").trim() || "uploaded-file";
            if (!state.files || state.files[cleanName] == null) return cleanName;

            const dotIndex = cleanName.lastIndexOf(".");
            const hasExtension = dotIndex > 0;
            const base = hasExtension ? cleanName.substring(0, dotIndex) : cleanName;
            const extension = hasExtension ? cleanName.substring(dotIndex) : "";
            let counter = 2;
            let candidate = `${base}-${counter}${extension}`;
            while (state.files[candidate] != null) {
                counter += 1;
                candidate = `${base}-${counter}${extension}`;
            }
            return candidate;
        }

        function renderFileList() {
            const names = Object.keys(state.files || {}).sort();
            if (!names.length) {
                selectedFileName = "";
                fileList.innerHTML = "<em>No files stored.</em>";
                return;
            }
            if (selectedFileName && !state.files[selectedFileName]) {
                selectedFileName = "";
            }
            fileList.innerHTML = names.map((name) => {
                const info = getFileInfo(name);
                const details = info.size != null ? ` <span class="file-size">(${escapeHtml(formatBytes(info.size))})</span>` : "";
                const selectedClass = name === selectedFileName ? " selected" : "";
                return `<div class="file-item${selectedClass}" data-file="${escapeHtmlAttr(name)}"><span>${escapeHtml(name)}</span>${details}</div>`;
            }).join("");
            fileList.querySelectorAll(".file-item").forEach((row) => {
                row.addEventListener("click", () => {
                    selectedFileName = row.getAttribute("data-file") || "";
                    renderFileList();
                });
            });
        }

        document.querySelector("." + ids.rootClass).querySelectorAll("[data-file-action]").forEach((btn) => {
            btn.onclick = async () => {
                btn.disabled = true;
                try {
                    const action = btn.getAttribute("data-file-action");
                    const name = selectedFileName;

                    if (action === "delete") {
                        if (!name || state.files[name] == null) return;
                        // Uploaded content may be referenced by other questions. Remove only this reference.
                        delete state.files[name];
                        selectedFileName = "";
                        renderFileList();
                        saveConfig();
                        return;
                    }

                    if (action === "download") {
                        if (!name || state.files[name] == null) return;
                        const info = getFileInfo(name);
                        let blob;
                        if (info.storedName) {
                            const response = await fetch(`${serviceBase}/files/download/${encodeURIComponent(info.storedName)}`, {
                                headers: await rest.authorization(),
                                credentials: "include"
                            });
                            if (!response.ok) throw new Error(`File download failed (HTTP ${response.status})`);
                            blob = await response.blob();
                        } else {
                            blob = new Blob([info.content || ""], { type: "text/plain" });
                        }
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = url;
                        a.download = name;
                        a.click();
                        setTimeout(() => URL.revokeObjectURL(url), 0);
                        return;
                    }

                    if (action === "upload") {
                        const file = fileUpload.files && fileUpload.files[0];
                        if (!file) return;
                        const uploaded = await requestFileUpload(file, serviceBase, rest);
                        const displayName = createUniqueDisplayName(uploaded.displayName || file.name);
                        state.files[displayName] = { storedName: uploaded.storedName, size: uploaded.size };
                        selectedFileName = displayName;
                        fileUpload.value = "";
                        renderFileList();
                        saveConfig();
                    }
                } catch (error) {
                    document.getElementById(ids.outputId).textContent = "Error: " + error.message;
                } finally { btn.disabled = false; }
            };
        });

        renderFileList();
    }

    async function requestFileUpload(file, serviceBase, rest) {
        const formData = new FormData();
        formData.append("file", file);
        const response = await fetch(serviceBase + "/files/upload", {
            method: "POST",
            headers: await rest.authorization(),
            credentials: "include",
            body: formData
        });
        if (!response.ok) throw new Error("File upload failed");
        return await response.json();
    }

    function formatBytes(value) {
        const bytes = Number(value || 0);
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
        return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
    }

    async function requestToken(service, teacherSecret) {
        try {
            const options = teacherSecret
                ? {method: "POST", credentials: "include", headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({secret: teacherSecret})}
                : {method: "GET", credentials: "include"};
            const response = await fetch(service + "/exectoken", options);
            if (!response.ok) return "";
            const body = await response.json();
            return typeof body?.token === "string" ? body.token : "";
        } catch (_) {
            return "";
        }
    }

    function createRestClient(service, {active = true, teacherSecret} = {}) {
        let tokenRequest;
        const readResponse = teacherSecret === undefined ? readExecutionResponse : readTeacherResponse;

        async function authorization() {
            if (!active) return {};
            tokenRequest ??= requestToken(service, teacherSecret).then(token => {
                if (!token) tokenRequest = undefined;
                return token;
            });
            const token = await tokenRequest;
            return token ? {Authorization: "Bearer " + token} : {};
        }

        async function postJson(path, body) {
            if (!active) throw new Error(EXECUTION_ERROR);
            try {
                const response = await fetch(service + path, {
                    method: "POST",
                    credentials: "include",
                    headers: {"Content-Type": "application/json", ...await authorization()},
                    body: JSON.stringify(body)
                });
                return await readResponse(response);
            } catch (error) {
                if (teacherSecret !== undefined || error?.publicMessage) throw error;
                throw new Error(EXECUTION_ERROR);
            }
        }

        return {authorization, postJson};
    }

    function bindAnswer(type, container, tagName, defaultCode, active) {
        let field = null;
        for (let scope = container; scope; scope = scope.parentElement) {
            const matches = scope.getElementsByClassName(tagName + "_inp");
            if (matches.length === 1) { field = matches[0]; break; }
            if (matches.length > 1) break; // Never pick another question's first field.
        }
        const key = JSON.stringify([type, tagName, defaultCode]);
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

    async function readExecutionResponse(response) {
        const text = await response.text();
        let data;
        try {
            data = JSON.parse(text);
        } catch (_) {
            throw new Error(EXECUTION_ERROR);
        }
        if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error(EXECUTION_ERROR);
        if (!response.ok) {
            const error = new Error(typeof data.output === "string" ? data.output : EXECUTION_ERROR);
            error.publicMessage = error.message;
            throw error;
        }
        return data;
    }


    async function readTeacherResponse(response) {
        const text = await response.text();
        let data;
        try {
            data = JSON.parse(text);
        } catch (_) {
            throw new Error(`HTTP ${response.status} from ${response.url}: expected JSON, received ${response.headers.get("content-type") || "an unknown content type"}. ${text.replace(/\s+/g, " ").slice(0, 160)}`);
        }
        if (!response.ok) {
            const detail = data?.output || data?.detail || data?.error || data;
            const message = typeof detail === "string" ? detail : JSON.stringify(detail);
            throw new Error(`HTTP ${response.status} from ${response.url}: ${message}`);
        }
        return data;
    }

    return {resetIconPath, resetIcon, decodeJsonData, serviceBase, namedDatasetVariables, parseJsonValue, datasetValue,
        datasetTextUnit, datasetUnitFromZe, configField, writeConfigField, escapeHtml, setupFileTab, bindAnswer, createRestClient};
})();
