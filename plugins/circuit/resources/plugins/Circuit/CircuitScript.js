var LeTToCircuit = (() => {
    const CIRCUIT_SCRIPT_COMMIT_HASH = "unknown";
    const grid = 10;
    const symbolWidth = 60;
    const componentLimit = 40;
    const bendLimit = 32;
    const wireClearance = 4;
    const inputOutputKind = "input_output";
    const twoPorts = [["a", 0, 20], ["b", symbolWidth, 20]];
    const resistorPath = "M0 20H15 M15 12H45V28H15Z M45 20H60";
    const diodeBody = "M0 20H18 M18 8L40 20L18 32Z M40 20H60";
    const diodePath = diodeBody + " M40 8V32";
    const sourcePath = "M0 20H14 M46 20H60 M14 20a16 16 0 1 0 32 0a16 16 0 1 0 -32 0";
    const transistorPorts = [["b", 0, 20], ["c", 50, 0], ["e", 50, 40]];
    const transistorPath = "M0 20H24 M24 8V32 M24 16L50 5V0 M24 24L50 35V40";
    const junction = {label: "Knoten", path: "M7 20H26 M34 20H53 M30 4V16 M30 16a4 4 0 1 0 0 8a4 4 0 1 0 0-8"};
    const kinds = {
        resistor: {label: "Widerstand", unit: "Ω", path: resistorPath, value: 1000},
        potentiometer: {label: "Potentiometer", unit: "Ω",
            path: resistorPath + " M30 0V12 M26 7L30 12L34 7", value: 1000,
            ports: [...twoPorts, ["w", 30, 0]],
            portLabels: {a: "Endanschluss A", b: "Endanschluss B", w: "Schleifer"}},
        capacitor: {label: "Kondensator", unit: "F", path: "M0 20H26 M26 7V33 M34 7V33 M34 20H60", value: 0.000001},
        inductor: {label: "Spule", unit: "H", path: "M0 20H10 A5 7 0 0 1 20 20 A5 7 0 0 1 30 20 A5 7 0 0 1 40 20 A5 7 0 0 1 50 20 H60", value: 0.001},
        diode: {label: "Diode", path: diodePath},
        zener: {label: "Zenerdiode", unit: "V", path: diodeBody + " M35 8H40V32H45", value: 5.1,
            portLabels: {a: "Anode", b: "Kathode"}},
        transistor_npn: {label: "NPN-Transistor", path: transistorPath + " M37 33L44 32L40 26", ports: transistorPorts},
        transistor_pnp: {label: "PNP-Transistor", path: transistorPath + " M38 25L31 27L35 33", ports: transistorPorts},
        opamp: {
            label: "Operationsverstärker",
            path: "M16 3L50 20L16 37Z M0 10H16 M0 30H16 M50 20H60 M30 0V10 M30 30V40"
                + " M19 10H25 M22 7V13 M19 30H25 M34 5H40 M37 2V8 M34 35H40",
            ports: [["in_plus", 0, 10], ["in_minus", 0, 30], ["out", symbolWidth, 20],
                ["v_plus", 30, 0], ["v_minus", 30, 40]],
            portLabels: {in_plus: "Nichtinvertierender Eingang (+)", in_minus: "Invertierender Eingang (−)",
                out: "Ausgang", v_plus: "Positive Versorgung (V+)", v_minus: "Negative Versorgung (V−)"},
        },
        valve: {label: "Stromventil", path: diodePath + " M34.5 23L40 32V40", ports: [...twoPorts, ["g", 40, 40]]},
        voltage: {label: "Spannungsquelle", unit: "V", path: sourcePath + " M14 20H46", value: 5,
            portLabels: {a: "Pluspol", b: "Minuspol"}},
        current: {label: "Stromquelle", unit: "A", path: sourcePath + " M30 4V36", value: 1,
            portLabels: {a: "Stromausgang", b: "Stromeingang"}},
        [inputOutputKind]: {label: "Input/Output", path: "M5 8H34L47 20L34 32H5Z M47 20H60",
            ports: [["a", symbolWidth, 20]], portLabels: {a: "Input/Output"}},
        ground: {label: "Masse", path: "M30 0V15 M17 15H43 M21 21H39 M26 27H34", ports: [["a", 30, 0]]},
    };

    const directions = ["top", "right", "bottom", "left"];
    function componentPorts(kind, {mirrored, rotation = 0}) {
        return (kinds[kind].ports ?? twoPorts).map(([id, x, y]) => {
            // The symbol is mirrored locally before JointJS rotates the whole element.
            if (mirrored) x = symbolWidth - x;
            const side = x === 0 ? 3 : x === symbolWidth ? 1 : y === 0 ? 0 : 2;
            return {id, x, y, direction: directions[(side + rotation / 90) % 4]};
        });
    }

    const empty = () => ({
        version: 1,
        topology: {components: [], junctions: [], wires: []},
        layout: {components: {}, junctions: {}, wires: {}, wire_routes: {}},
    });
    function read(raw) {
        const circuit = LeTToPluginClient.parseJsonValue(raw);
        if (circuit?.version !== 1 || !Array.isArray(circuit.topology?.components)
                || !Array.isArray(circuit.topology?.junctions) || !Array.isArray(circuit.topology?.wires)) {
            return null;
        }
        circuit.layout ??= {};
        for (const key of ["components", "junctions", "wires", "wire_routes"]) circuit.layout[key] ??= {};
        return circuit;
    }

    function readPublicConfig(config) {
        return {
            starter: read(config?.starter) || empty(),
            allowed: Array.isArray(config?.allowed) ? config.allowed : Object.keys(kinds),
        };
    }

    function serviceBase(dto, fallback) {
        return LeTToPluginClient.serviceBase("/plugincircuit", dto.serviceBase, dto.params?.serviceBase, fallback);
    }

    const defaultPlacement = index => ({x: 40 + (index % 6) * 90, y: 40 + Math.floor(index / 6) * 70});

    function removeObjects(diagram, ids) {
        const {topology, layout} = diagram;
        topology.components = topology.components.filter(part => !ids.has(part.id));
        topology.junctions = topology.junctions.filter(key => !ids.has(key));
        topology.wires = topology.wires.filter(wire => {
            if (!ids.has(wire.id) && !ids.has(wire.start.id) && !ids.has(wire.end.id)) return true;
            delete layout.wires[wire.id];
            delete layout.wire_routes[wire.id];
            return false;
        });
        for (const id of ids) {
            delete layout.components[id];
            delete layout.junctions[id];
        }
    }

    function syncInputOutputs(diagram, reference) {
        const referenceIds = new Set(reference.topology.components
            .filter(part => part.kind === inputOutputKind).map(part => part.id));
        const obsolete = new Set(diagram.topology.components
            .filter(part => part.kind === inputOutputKind && !referenceIds.has(part.id)).map(part => part.id));
        if (obsolete.size) removeObjects(diagram, obsolete);

        const existingIds = new Set(diagram.topology.components.map(part => part.id));
        let changed = obsolete.size > 0;
        reference.topology.components.forEach((part, index) => {
            if (!referenceIds.has(part.id) || existingIds.has(part.id)) return;
            diagram.topology.components.push({...part});
            diagram.layout.components[part.id] = {...(reference.layout.components[part.id] || defaultPlacement(index))};
            changed = true;
        });
        return changed;
    }

    function node(tag, props = {}) {
        return Object.assign(document.createElement(tag), props);
    }

    function numberInput(max = 1e15) {
        return node("input", {type: "number", min: 0, max, step: "any"});
    }

    function statusLine() {
        const status = node("p", {className: "circuit-status"});
        status.setAttribute("role", "status");
        return status;
    }

    function button(label, action) {
        const control = node("button", {type: "button", className: "cfg-btn", textContent: label});
        control.addEventListener("click", action);
        return control;
    }

    function symbolPreview(path) {
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("class", "circuit-symbol-preview");
        svg.setAttribute("viewBox", "-2 -2 64 44");
        svg.setAttribute("aria-hidden", "true");
        const shape = document.createElementNS(svg.namespaceURI, "path");
        shape.setAttribute("d", path);
        svg.append(shape);
        return svg;
    }

    const jointVersion = "4.3.5";
    const jointAsset = `vendor/joint-${jointVersion}.min.js`;
    const circuitScriptUrl = document.currentScript?.src;
    const circuitScriptLocation = circuitScriptUrl ? new URL(circuitScriptUrl) : null;
    function localAsset(filename) {
        return circuitScriptLocation?.pathname.endsWith("/CircuitScript.js")
            && /^https?:$/.test(circuitScriptLocation.protocol)
            ? new URL(filename, circuitScriptLocation).href : `/images/plugins/Circuit/${filename}`;
    }
    const libraries = new Map();
    const installedJoint = () => window.joint?.version === jointVersion ? window.joint : null;

    async function loadJointFrom(urls) {
        for (const src of urls) {
            const joint = await new Promise(resolve => {
                const script = node("script", {src});
                function finish(loaded) {
                    if (!loaded) script.remove();
                    resolve(loaded);
                }
                script.onload = () => finish(installedJoint());
                script.onerror = () => finish(null);
                document.head.append(script);
            });
            if (joint) return joint;
        }
        throw new Error("JointJS konnte nicht geladen werden. Geprüfte Pfade: " + [...urls].join(", "));
    }

    function loadJoint(service) {
        const joint = installedJoint();
        if (joint) return Promise.resolve(joint);
        if (!libraries.has(service)) {
            const urls = new Set();
            for (const candidate of [
                localAsset(jointAsset),
                `${service}/static/${jointAsset}`,
                `/plugincircuit/static/${jointAsset}`,
                `/images/plugins/Circuit/${jointAsset}`,
            ]) {
                try {
                    urls.add(new URL(candidate, document.baseURI).href);
                } catch (_) {
                    // The other paths still apply when LeTTo supplies an invalid service URL.
                }
            }
            libraries.set(service, loadJointFrom(urls).catch(error => {
                libraries.delete(service);
                throw error;
            }));
        }
        return libraries.get(service);
    }

    function createBuildInfo(service, scripts = []) {
        const info = node("div", {className: "build-info circuit-build-info"});
        const versions = new Map(scripts);
        versions.set("Editorskript", CIRCUIT_SCRIPT_COMMIT_HASH);
        const scriptValues = Array.from(versions, ([label, hash]) => addValue(label, hash || "unknown"));
        const serverValue = addValue("Server", "");
        const warning = node("span", {role: "status"});
        info.append(warning);

        function addValue(label, hash) {
            const value = node("code", {textContent: hash});
            const entry = node("span");
            entry.append(label + " ", value);
            info.append(entry);
            return value;
        }

        async function showServerHash() {
            let hash;
            try {
                const response = await fetch(service + "/buildhash", {cache: "no-store"});
                if (!response.ok) return;
                ({commitHash: hash} = await response.json());
            } catch (_) {
                return;
            }
            if (typeof hash !== "string" || !hash) return;
            serverValue.textContent = hash;
            let mismatch = false;
            for (const script of scriptValues) {
                const different = hash !== "unknown" && script.textContent !== "unknown"
                    && script.textContent !== hash;
                script.classList.toggle("build-mismatch-text", different);
                mismatch ||= different;
            }
            info.classList.toggle("build-mismatch", mismatch);
            serverValue.classList.toggle("build-mismatch-text", mismatch);
            warning.textContent = mismatch ? "Build-Stände weichen ab." : "";
        }

        showServerHash();
        return info;
    }

    function styles() {
        if (document.getElementById("letto-circuit-style")) return;
        const style = node("style", {id: "letto-circuit-style", textContent: `
            .letto-circuit {
                --circuit-bg: var(--cfg-bg, var(--ion-background-color, var(--cfg-fallback-bg, #fff)));
                --circuit-fg: var(--cfg-fg, var(--ion-text-color, var(--cfg-fallback-fg, #222428)));
                --circuit-toolbar: var(--cfg-toolbar, var(--ion-color-light, var(--cfg-fallback-toolbar, #f4f5f8)));
                --circuit-border: var(--cfg-border, var(--ion-color-light-shade, var(--cfg-fallback-border, #d7d8da)));
                --circuit-muted: var(--cfg-muted, var(--ion-color-medium-shade, var(--cfg-fallback-muted, #636469)));
                --circuit-accent: var(--cfg-accent, var(--ion-color-primary, #3880ff));
                --circuit-danger: var(--cfg-danger, var(--ion-color-danger, #eb445a));
                --circuit-selected: var(--cfg-selected, color-mix(in srgb, var(--circuit-accent) 15%, var(--circuit-bg)));
                color: var(--circuit-fg);
                background: var(--circuit-bg);
                color-scheme: light;
                font: 14px/1.45 var(--ion-font-family, Arial, sans-serif);
                min-width: 0;
            }
            .letto-circuit[data-plugin-dark="true"] { color-scheme: dark; }
            .letto-circuit :is(.circuit-tools, .circuit-fields, .circuit-tabs) {
                display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
            }
            .letto-circuit .circuit-tools {
                padding: 8px; background: var(--circuit-toolbar); border-radius: 6px;
            }
            .letto-circuit :is(.circuit-tools, .circuit-fields) label:not([hidden]) {
                display: inline-flex; gap: 6px; align-items: center;
            }
            .letto-circuit .circuit-symbol-list {
                max-block-size: 12rem; overflow-y: auto;
            }
            .letto-circuit .circuit-symbol-list label {
                display: flex; align-items: center; gap: 8px; padding: 3px 6px; cursor: pointer;
            }
            .letto-circuit .circuit-symbol-list label:has(input:disabled) {
                color: var(--circuit-muted); cursor: default;
            }
            .letto-circuit .circuit-symbol-list label:has(input:enabled):hover { background: var(--circuit-selected); }
            .letto-circuit .circuit-symbol-preview {
                width: 42px; height: 28px; flex: none; fill: none; stroke: currentColor; stroke-width: 2;
            }
            .letto-circuit :is(button, input[type=number]) {
                color: inherit; background: var(--circuit-bg); border: 1px solid var(--circuit-border);
                padding: 6px 8px; border-radius: 4px; font: inherit;
            }
            .letto-circuit button { cursor: pointer; padding: 6px 12px; }
            .letto-circuit button:disabled { opacity: .5; cursor: not-allowed; }
            .letto-circuit input[type=checkbox] { accent-color: var(--circuit-accent); }
            .letto-circuit :is(button, input, summary, a, .circuit-stage):focus-visible {
                outline: 2px solid var(--circuit-accent); outline-offset: 2px;
            }
            .letto-circuit :is(.circuit-tools, .circuit-palette) button:is(:hover:not(:disabled), [aria-pressed="true"]) {
                background: var(--circuit-selected);
            }
            .letto-circuit :is(.circuit-tools, .circuit-palette) button[aria-pressed="true"] {
                border-color: var(--circuit-accent);
            }
            .letto-circuit .circuit-workspace {
                display: flex; height: 370px; gap: 4px; margin-block: 4px;
            }
            .letto-circuit .circuit-palette {
                display: flex; flex-direction: column; flex: none; gap: 4px;
                overflow-y: auto; padding: 6px;
                border: 1px solid var(--circuit-border); border-radius: 4px;
                background: var(--circuit-toolbar);
            }
            .letto-circuit .circuit-palette button.cfg-btn {
                display: grid; place-items: center; flex: none; min-height: 40px; padding: 4px;
            }
            .letto-circuit .circuit-stage {
                flex: 1; min-width: 0; overflow: auto;
                border: 1px solid var(--circuit-border); border-radius: 4px;
                background: var(--circuit-bg) radial-gradient(
                    color-mix(in srgb, var(--circuit-fg) 22%, var(--circuit-bg)) 1px, transparent 1px
                ) 0 0 / ${grid}px ${grid}px;
            }
            .letto-circuit .circuit-paper { line-height: 0; }
            .letto-circuit .circuit-paper svg { display: block; }
            .letto-circuit .joint-marker-vertex { fill: var(--circuit-accent); stroke: var(--circuit-bg); }
            .letto-circuit .joint-vertices-path { cursor: cell; }
            .letto-circuit .circuit-status { margin: 4px 8px; color: var(--circuit-muted); }
            .letto-circuit .circuit-status:empty { display: none; }
            .letto-circuit .circuit-build-info {
                display: flex; flex-wrap: wrap; gap: 4px 16px; padding: 8px;
                border: 1px solid var(--circuit-border); border-radius: 6px;
                background: var(--circuit-toolbar);
            }
            .letto-circuit .circuit-build-info.build-mismatch { border-color: var(--circuit-danger); }
            .letto-circuit .circuit-build-info .build-mismatch-text,
            .letto-circuit .circuit-build-info [role="status"] { color: var(--circuit-danger); }
            .letto-circuit .circuit-build-info [role="status"]:empty { display: none; }
            .letto-circuit .circuit-build-details { margin: 4px 8px; }
            .letto-circuit .circuit-build-details summary { cursor: pointer; color: var(--circuit-muted); }
            .letto-circuit.circuit-config {
                display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr);
                align-items: start; gap: 8px;
            }
            .letto-circuit.circuit-config .circuit-editors.tab-panels {
                padding: 8px; border-top: 0; border-radius: 0 0 8px 8px;
            }
            .letto-circuit .circuit-config-help { padding: 8px; }
            .letto-circuit .circuit-config-help summary { cursor: pointer; font-weight: bold; }
            .letto-circuit .circuit-config-help ul { padding-inline-start: 20px; }
            .letto-circuit .circuit-config-help li + li { margin-block-start: 8px; }
            .letto-circuit .circuit-config-help a { color: var(--circuit-accent); }
            .letto-circuit fieldset {
                min-width: 0; margin: 8px 0 0; border: 1px solid var(--circuit-border); border-radius: 6px;
            }
            .letto-circuit input[type=number] { width: 7em; }
            @media (max-width: 840px) {
                .letto-circuit.circuit-config { grid-template-columns: minmax(0, 1fr); }
            }
        `});
        document.head.append(style);
    }

    function root(container) {
        styles();
        const section = node("section", {className: "letto-circuit"});
        container.replaceChildren(section);
        window.PluginEditorTheme?.bind(section);
        return section;
    }

    function mount(section, joint, initial, allowed, editable, onChange, {
        editInputOutputs = false, inputOutputReference = null, canFitInputOutputs = () => true,
    } = {}) {
        const graph = new joint.dia.Graph();
        // JointJS's default obstacle map uses unrotated model boxes. Share the actual bounds
        // across all route searches until an element moves or the diagram is rebuilt.
        let obstacles;
        graph.on("change:position", () => { obstacles = null; });
        function isPointObstacle(position) {
            obstacles ??= graph.getElements().map(cell => cell.getBBox({rotate: true}).inflate(wireClearance));
            return obstacles.some(box => box.containsPoint(position));
        }

        const tools = node("div", {className: "circuit-tools"});
        const workspace = node("div", {className: "circuit-workspace"});
        const stage = node("div", {className: "circuit-stage"});
        const palette = node("div", {className: "circuit-palette"});
        palette.setAttribute("role", "group");
        palette.setAttribute("aria-label", "Bauteilbibliothek");
        const canvas = node("div", {className: "circuit-paper"});
        const status = statusLine();
        stage.setAttribute("aria-label", "Schaltplan");
        stage.tabIndex = 0;
        stage.append(canvas);
        workspace.append(stage);
        if (editable) {
            section.append(tools);
            workspace.append(palette);
        }
        section.append(workspace, status);

        const paper = new joint.dia.Paper({
            el: canvas, model: graph, gridSize: grid, clickThreshold: 4, moveThreshold: 2,
            interactive: view => editable && view.model.isElement() && !placement && !pending,
            defaultConnectionPoint: {name: "anchor"},
            defaultConnector: {name: "jumpover", args: {size: 4}},
            cellViewNamespace: joint.shapes,
        });
        let diagram = initial;
        let placement = null;
        let selected = null;
        let pending = null;
        let bends = [];
        let preview = null;
        let partPreview = null;
        let previewPointer = null;
        let previewRouter = "orthogonal";
        const undoStack = [];
        const redoStack = [];
        const id = () => "c" + Array.from(crypto.getRandomValues(new Uint32Array(2)), n => n.toString(36)).join("-");
        const same = (a, b) => a.id === b.id && a.port === b.port;
        const portKey = (id, port) => `${id}:${port}`;
        const point = (x, y, step = grid) => ({
            x: Math.max(0, Math.min(5000, Math.round(x / step) * step)),
            y: Math.max(0, Math.min(5000, Math.round(y / step) * step)),
        });
        const partPosition = (x, y) => point(x - symbolWidth / 2, y - 20);
        const stroke = "var(--circuit-fg)";
        const accent = "var(--circuit-accent)";
        const junctionDot = {r: 4, fill: stroke, strokeWidth: 2};
        const actions = new Map();

        const selection = () => diagram.topology.components.find(part => part.id === selected);
        const isJunction = cell => cell.get("type") === "circuit.Junction";
        const isLockedInputOutput = part => !editInputOutputs && part?.kind === inputOutputKind;
        const inputOutputCount = circuit => circuit.topology.components.filter(part => part.kind === inputOutputKind).length;
        function editPlacement(edit) {
            change(() => {
                const pos = diagram.layout.components[selected] ??= {...graph.getCell(selected).position()};
                edit(pos);
            });
        }
        const rotate = button("Drehen", () => editPlacement(pos => {
            pos.rotation = ((pos.rotation || 0) + 90) % 360;
        }));
        rotate.setAttribute("aria-keyshortcuts", "Control+R Meta+R");
        rotate.title = "Um 90° drehen (Strg+R / ⌘R)";
        const mirror = button("Spiegeln", () => editPlacement(pos => {
            pos.mirrored = !pos.mirrored;
        }));
        mirror.setAttribute("aria-keyshortcuts", "Control+E Meta+E");
        mirror.title = "Symbol spiegeln (Strg+E / ⌘E)";
        const remove = button("Löschen", () => {
            if (!selected || isLockedInputOutput(selection())) return;
            change(() => {
                removeObjects(diagram, new Set([selected]));
                if (pending?.id === selected) {
                    pending = null;
                    bends = [];
                }
                selected = null;
            });
        });
        const undo = button("Rückgängig", () => restore(undoStack, redoStack));
        const redo = button("Wiederholen", () => restore(redoStack, undoStack));
        const cancel = button("Abbrechen", () => {
            selected = pending = placement = null;
            bends = [];
            refresh("Auswahl aufgehoben.");
        });
        cancel.setAttribute("aria-keyshortcuts", "Escape");
        cancel.title = "Auswahl aufheben oder Zeichnen abbrechen (Esc)";
        const value = numberInput();
        const valueLabel = node("label");
        const unit = node("span");
        valueLabel.append(unit, value);
        value.addEventListener("change", () => {
            const part = selection();
            if (!part || !value.checkValidity()) return;
            change(() => { part.value = value.value === "" ? null : value.valueAsNumber; });
        });

        if (editable) {
            const logo = node("img", {src: localAsset("circuit-logo.png"), alt: "Circuit", width: 32, height: 32});
            logo.addEventListener("error", () => logo.remove(), {once: true});
            tools.append(logo, rotate, mirror, remove, undo, redo, cancel, valueLabel);
        }

        function setAllowed(types) {
            if (!editable) return;
            palette.replaceChildren();
            actions.clear();
            const available = types.filter(type => Object.hasOwn(kinds, type)
                && (editInputOutputs || type !== inputOutputKind));
            for (const type of [...available, "junction"]) {
                const {label, path} = type === "junction" ? junction : kinds[type];
                const control = button("", () => {
                    placement = placement === type ? null : type;
                    pending = null;
                    bends = [];
                    refresh();
                });
                control.title = label;
                control.setAttribute("aria-label", label);
                control.append(symbolPreview(path));
                actions.set(type, control);
                palette.append(control);
            }
            if (!actions.has(placement)) placement = null;
            refresh();
        }

        function refresh(message) {
            for (const [type, control] of actions) control.setAttribute("aria-pressed", String(placement === type));
            const part = selection();
            rotate.disabled = mirror.disabled = !part;
            mirror.setAttribute("aria-pressed", String(Boolean(part && diagram.layout.components[part.id]?.mirrored)));
            remove.disabled = !selected || isLockedInputOutput(part);
            undo.disabled = !undoStack.length;
            redo.disabled = !redoStack.length;
            const selectedCell = selected && graph.getCell(selected);
            const junctionSelected = selectedCell && isJunction(selectedCell);
            const wireSelected = selectedCell?.isLink();
            cancel.disabled = !pending && !placement && !wireSelected && !junctionSelected;
            const symbol = part && kinds[part.kind]?.unit;
            valueLabel.hidden = !symbol;
            value.disabled = !symbol;
            unit.textContent = symbol ? "Wert (" + symbol + ")" : "";
            value.value = part?.value ?? "";
            status.textContent = message || (pending ? "Zielanschluss, Leitung oder Knickpunkt wählen. Mit Strg-Klick schräg abschließen."
                : placement ? "Position im Raster wählen."
                : junctionSelected ? "Knoten ziehen oder erneut anklicken, um eine Leitung zu beginnen."
                : wireSelected ? "Leitung ziehen, um einen Knickpunkt zu setzen. Knickpunkt verschieben oder per Doppelklick löschen."
                : editable ? "Bauteil auswählen oder zwei Anschlüsse verbinden." : "Schreibgeschützte Ansicht");
            for (const cell of graph.getCells()) {
                if (cell === preview) continue;
                const color = cell.id === selected ? accent : stroke;
                if (cell.isLink()) {
                    cell.attr("line/stroke", color);
                    updateVertexTools(cell, editable && cell === selectedCell && !pending && !placement);
                } else if (isJunction(cell)) {
                    const highlighted = cell.id === selected || cell.id === pending?.id;
                    cell.portProp("junction", "attrs/halo/stroke", highlighted ? accent : "none");
                } else {
                    cell.attr("symbol/stroke", color);
                    for (const port of cell.getPorts()) {
                        const armed = pending && same(pending, {id: cell.id, port: port.id});
                        cell.portProp(port.id, "attrs/dot/stroke", armed ? accent : stroke);
                    }
                }
            }
            updatePreview();
        }

        function addPart(part, index, wireCounts) {
            if (!Object.hasOwn(kinds, part.kind)) return;
            const data = kinds[part.kind];
            const pos = diagram.layout.components[part.id] || defaultPlacement(index);
            const ports = componentPorts(part.kind, pos);
            const label = part.value == null ? data.label : part.value + " " + data.unit;
            const transform = pos.mirrored ? `translate(${symbolWidth} 0) scale(-1 1)` : null;
            const cursor = editable ? "pointer" : "default";
            const element = new joint.dia.Element({
                type: "circuit.Component", id: part.id, position: {x: pos.x, y: pos.y}, angle: pos.rotation || 0,
                size: {width: symbolWidth, height: 40},
                markup: [
                    {tagName: "rect", selector: "selectionArea"},
                    {tagName: "path", selector: "symbol"},
                    {tagName: "text", selector: "caption"},
                ],
                attrs: {
                    selectionArea: {x: -5, y: -5, width: symbolWidth + 10, height: 50, fill: "transparent",
                        pointerEvents: editable ? "all" : "none", cursor},
                    symbol: {d: data.path, transform, stroke, strokeWidth: 2, fill: "none", pointerEvents: "all", cursor},
                    caption: {text: label, x: 30, y: 49, textAnchor: "middle", fill: stroke, fontSize: 12, cursor},
                },
                ports: {
                    groups: Object.fromEntries(ports.map(({id: key, x, y}) => {
                        const count = wireCounts.get(portKey(part.id, key)) ?? 0;
                        const dot = count > 1 ? junctionDot : {r: 5, fill: "var(--circuit-bg)", strokeWidth: 1.5};
                        return [key, {
                            position: {name: "absolute", args: {x, y}},
                            markup: [{tagName: "circle", selector: "dot", children: data.portLabels
                                ? [{tagName: "title", textContent: data.portLabels[key]}] : []}],
                            attrs: {dot: {...dot, stroke, opacity: count === 1 ? 0 : 1,
                                pointerEvents: "all", cursor: editable ? "crosshair" : "default"}},
                        }];
                    })),
                    items: ports.map(({id, direction}) => ({id, group: id, direction})),
                },
            });
            graph.addCell(element);
        }

        function addJunction(key) {
            const pos = diagram.layout.junctions[key] || {x: 40, y: 40};
            graph.addCell(new joint.dia.Element({
                type: "circuit.Junction", id: key, position: pos, size: {width: 1, height: 1}, markup: [],
                ports: {groups: {junction: {
                    position: {name: "absolute", args: {x: 0, y: 0}},
                    markup: [{tagName: "circle", selector: "halo"}, {tagName: "circle", selector: "dot"}],
                    attrs: {
                        halo: {r: 9, fill: "transparent", strokeWidth: 2, cursor: editable ? "move" : "default"},
                        dot: {...junctionDot, stroke, pointerEvents: "none"},
                    },
                }}, items: [{id: "junction", group: "junction"}]},
            }));
        }

        function wireRoute(id) {
            return diagram.layout.wire_routes[id] === "orthogonal" ? "orthogonal" : "normal";
        }

        const linkEndpoint = ({id, port}) => ({id, port: port ?? "junction"});
        const portDirection = end => end.port && graph.getCell(end.id)?.getPort(end.port)?.direction;

        function wirePath(start, target, vertices, mode) {
            const source = linkEndpoint(start);
            const route = mode === "orthogonal" ? joint.routers.manhattan : joint.routers.metro;
            const args = {step: grid, padding: wireClearance, isPointObstacle};
            const from = portDirection(source);
            const to = portDirection(target);
            if (from) args.startDirections = [from];
            if (to) args.endDirections = [to];
            function router(points, options, view) {
                // A component may temporarily cover a saved bend. Keep it in the layout for later.
                const via = points.filter(p => !isPointObstacle(p));
                const {sourceAnchor: a, targetAnchor: b} = view;
                // Facing pins one grid step apart have no free routing point between them.
                if (!via.length && (a.x === b.x || a.y === b.y) && a.distance(b) <= grid) return [];
                return route(via, args, view);
            }
            return {source, target, vertices, router};
        }

        function endpointAt(view, event) {
            if (!view?.model.isElement()) return null;
            const port = event.target.closest("[port]")?.getAttribute("port");
            return port ? {id: view.model.id, port: port === "junction" ? null : port} : null;
        }

        function addWire(wire) {
            graph.addCell(new joint.shapes.standard.Link({
                id: wire.id, z: -1,
                ...wirePath(wire.start, linkEndpoint(wire.end), diagram.layout.wires[wire.id] || [], wireRoute(wire.id)),
                attrs: {line: {stroke, strokeWidth: 2, targetMarker: null, sourceMarker: null},
                    wrapper: {strokeWidth: 12}},
            }));
        }

        function updateVertexTools(link, active) {
            const view = paper.findViewByModel(link);
            if (!active) {
                // After Escape the handle still needs its pointerup to restore paper events.
                if (!graph.hasActiveBatch("vertex-move")) view.removeTools();
                return;
            }
            const canAdd = link.vertices().length < bendLimit;
            const name = canAdd ? "vertices" : "vertices-at-limit";
            if (view.hasTools(name)) return;
            view.addTools(new joint.dia.ToolsView({
                name,
                tools: [new joint.linkTools.Vertices({
                    // Keep the wire's hit area behind the component ports and junctions.
                    vertexAdding: canAdd && {interactiveLinkNode: "wrapper"},
                    snapRadius: grid / 2,
                })],
            }));
        }

        function rerouteWires() {
            for (const link of graph.getLinks()) paper.findViewByModel(link)?.requestConnectionUpdate();
        }

        function saveVertices(link) {
            const previous = diagram.layout.wires[link.id] || [];
            if (link.id !== selected) {
                link.vertices(previous);
                refresh("Auswahl aufgehoben.");
                return;
            }
            const vertices = link.vertices().map(({x, y}) => point(x, y, 1));
            if (vertices.some(p => isPointObstacle(p) && !previous.some(v => v.x === p.x && v.y === p.y))) {
                link.vertices(previous);
                refresh("Knickpunkte müssen außerhalb von Bauteilen und Verbindungsknoten liegen.");
                return;
            }
            link.vertices(vertices);
            change(() => {
                if (vertices.length) diagram.layout.wires[link.id] = vertices;
                else delete diagram.layout.wires[link.id];
            }, false);
            resize();
        }

        // JointJS batches a drag (including insertion), but removes a vertex directly on double-click.
        graph.on("batch:stop", ({batchName, cell}) => {
            if (batchName === "vertex-move") saveVertices(cell);
        });
        graph.on("change:vertices", (link, vertices, options) => {
            if (!options.ui || graph.hasActiveBatch(["vertex-add", "vertex-move"])) return;
            saveVertices(link);
            // Without a batch end, JointJS does not refresh bridges on the other wires.
            rerouteWires();
        });

        function closestWirePoint(view, position) {
            // A crossing bridge is only decoration. Split the underlying wire on its actual route.
            return new joint.g.Polyline([view.sourcePoint, ...view.route, view.targetPoint]).closestPoint(position);
        }

        function wirePreviewTarget(event) {
            const {x, y} = paper.clientToLocalPoint(event.clientX, event.clientY);
            const view = paper.findView(event.target);
            const end = endpointAt(view, event);
            if (end && !same(pending, end)) return linkEndpoint(end);
            if (view?.model.isLink()) {
                const closest = closestWirePoint(view, paper.snapToGrid(event.clientX, event.clientY));
                if (closest) return point(closest.x, closest.y, 1);
            }
            return {x, y};
        }

        function showPartPreview(type, event) {
            if (!partPreview || partPreview.attr("data-kind") !== type) {
                partPreview?.remove();
                const {path, ports = twoPorts} = kinds[type];
                partPreview = joint.V("g", {
                    class: "circuit-part-preview", "data-kind": type, "aria-hidden": "true",
                    "pointer-events": "none", fill: "none", stroke: "#3880ff", "stroke-width": 2,
                }, [
                    joint.V("path", {d: path}),
                    ...ports.map(([, cx, cy]) => joint.V("circle", {
                        cx, cy, r: 5, fill: "var(--circuit-bg)", "stroke-width": 1.5,
                    })),
                ]);
                partPreview.appendTo(paper.getLayerView("front").el);
            }
            const mouse = paper.snapToGrid(event.clientX, event.clientY);
            const {x, y} = partPosition(mouse.x, mouse.y);
            partPreview.attr("transform", `translate(${x} ${y})`);
        }

        function updatePreview(event) {
            if (!pending && !placement) previewPointer = null;
            else if (event && Number.isFinite(event.clientX) && Number.isFinite(event.clientY)) {
                previewPointer = event;
                previewRouter = routerForEvent(event);
            }

            if (placement && placement !== "junction" && previewPointer) {
                showPartPreview(placement, previewPointer);
            } else {
                partPreview?.remove();
                partPreview = null;
            }

            if (!pending || !previewPointer) {
                preview?.remove();
                preview = null;
                return;
            }

            const route = wirePath(pending, wirePreviewTarget(previewPointer), [...bends], previewRouter);
            if (preview) {
                preview.set(route);
            } else {
                preview = new joint.shapes.standard.Link({
                    ...route, z: -1,
                    attrs: {
                        root: {pointerEvents: "none", "aria-hidden": "true"},
                        line: {stroke: accent, strokeWidth: 2, strokeDasharray: "6 4",
                            targetMarker: null, sourceMarker: null},
                        wrapper: {pointerEvents: "none"},
                    },
                });
                graph.addCell(preview);
            }
        }

        function resize() {
            const extents = [...graph.getElements().map(cell => cell.getBBox().bottomRight()),
                ...Object.values(diagram.layout.wires).flat()];
            paper.setDimensions(Math.max(stage.clientWidth, 320, ...extents.map(p => p.x + 65)),
                Math.max(368, ...extents.map(p => p.y + 55)));
        }

        function draw() {
            preview = null;
            graph.clear();
            obstacles = null;
            const wireCounts = new Map();
            for (const {start, end} of diagram.topology.wires) {
                for (const {id, port} of [start, end]) {
                    const key = portKey(id, port);
                    wireCounts.set(key, (wireCounts.get(key) ?? 0) + 1);
                }
            }
            diagram.topology.components.forEach((part, index) => addPart(part, index, wireCounts));
            diagram.topology.junctions.forEach(addJunction);
            diagram.topology.wires.forEach(addWire);
            resize();
            refresh();
        }

        function change(edit, redraw = true) {
            const before = JSON.stringify(diagram);
            edit();
            if (JSON.stringify(diagram) !== before) {
                undoStack.push(before);
                if (undoStack.length > 50) undoStack.shift();
                redoStack.length = 0;
                onChange(diagram);
            }
            if (redraw) draw();
            else refresh();
        }

        function restore(from, to) {
            if (!from.length) return;
            const restored = read(from.at(-1));
            if (inputOutputReference) syncInputOutputs(restored, inputOutputReference);
            if (restored.topology.components.length > componentLimit) {
                refresh("Die vorgegebenen Input/Output-Anschlüsse und Bauteile überschreiten zusammen das Bauteillimit.");
                return;
            }
            if (editInputOutputs && !canFitInputOutputs(inputOutputCount(restored))) {
                refresh("Für die Input/Output-Anschlüsse ist in der Startschaltung kein Platz mehr.");
                return;
            }
            to.push(JSON.stringify(diagram));
            from.pop();
            diagram = restored;
            selected = pending = placement = null;
            bends = [];
            onChange(diagram);
            draw();
        }

        function connect(start, end, vertices, route) {
            const wire = {id: id(), start, end};
            diagram.topology.wires.push(wire);
            if (vertices.length) diagram.layout.wires[wire.id] = vertices;
            diagram.layout.wire_routes[wire.id] = route;
        }

        function routerForEvent(event) {
            return event.ctrlKey || event.metaKey ? "normal" : "orthogonal";
        }

        function finish(end, event) {
            if (!pending) {
                pending = end;
                refresh();
                updatePreview(event);
                return;
            }
            const duplicate = diagram.topology.wires.some(wire =>
                (same(wire.start, pending) && same(wire.end, end)) || (same(wire.end, pending) && same(wire.start, end)));
            if (same(pending, end) || duplicate) {
                refresh("Diese Verbindung ist bereits vorhanden oder endet am Startanschluss.");
                return;
            }
            if (diagram.topology.wires.length >= 160) {
                refresh("Maximal 160 Leitungen.");
                return;
            }
            change(() => {
                connect(pending, end, bends, routerForEvent(event));
                pending = null;
                bends = [];
            });
        }

        paper.on("blank:pointerclick", (event, x, y) => {
            if (!editable) return;
            stage.focus({preventScroll: true});
            if (!placement) {
                if (pending && bends.length < bendLimit) bends.push(point(x, y));
                selected = null;
                refresh();
                updatePreview(event);
                return;
            }
            const type = placement;
            const junction = type === "junction";
            if (junction ? diagram.topology.junctions.length >= 80 : diagram.topology.components.length >= componentLimit) {
                refresh("Das Bauteil- oder Knotenlimit ist erreicht.");
                return;
            }
            if (type === inputOutputKind && !canFitInputOutputs(inputOutputCount(diagram) + 1)) {
                refresh("Für weitere Input/Output-Anschlüsse ist in der Startschaltung kein Platz mehr.");
                return;
            }
            change(() => {
                selected = id();
                if (junction) {
                    diagram.topology.junctions.push(selected);
                    diagram.layout.junctions[selected] = point(x, y);
                } else {
                    diagram.topology.components.push({id: selected, kind: type, value: kinds[type].value ?? null});
                    diagram.layout.components[selected] = {...partPosition(x, y), rotation: 0};
                }
                placement = null;
            });
        });

        paper.on("element:pointerdown", (view, event) => {
            if (editable && endpointAt(view, event)?.port) view.preventDefaultInteraction(event);
        });
        paper.on("element:pointerclick", (view, event) => {
            if (!editable) return;
            stage.focus({preventScroll: true});
            const wasSelected = selected === view.model.id;
            selected = view.model.id;
            const end = endpointAt(view, event);
            if (!end) return refresh();
            placement = null;
            if (end.port === null && !pending && !wasSelected) return refresh();
            finish(end, event);
        });
        paper.on("element:pointerup", (view, event) => {
            if (!editable || pending || placement) return;
            const cell = view.model;
            const previous = diagram.layout.components[cell.id] || diagram.layout.junctions[cell.id];
            const {x, y} = cell.position();
            if (previous?.x === x && previous?.y === y) return;
            const pos = point(x, y);
            if (x !== pos.x || y !== pos.y) cell.position(pos.x, pos.y);
            if (isJunction(cell)) {
                // A short drag can also fall within the paper's click threshold.
                event.stopPropagation();
                stage.focus({preventScroll: true});
                selected = cell.id;
            }
            // JointJS only reroutes connected wires automatically when an obstacle moves.
            rerouteWires();
            change(() => {
                if (isJunction(cell)) diagram.layout.junctions[cell.id] = pos;
                else diagram.layout.components[cell.id] = {...previous, ...pos, rotation: cell.angle()};
            }, false);
            resize();
        });
        paper.on("link:pointerclick", (view, event, x, y) => {
            if (!editable) return;
            stage.focus({preventScroll: true});
            selected = view.model.id;
            if (!pending && placement !== "junction") { refresh(); return; }
            if (diagram.topology.junctions.length >= 80 || diagram.topology.wires.length + (pending ? 2 : 1) > 160) {
                refresh("Das Leitungs- oder Knotenlimit ist erreicht.");
                return;
            }
            const wire = diagram.topology.wires.find(item => item.id === view.model.id);
            if (pending && (same(wire.start, pending) || same(wire.end, pending))) {
                refresh("Der Startanschluss liegt bereits an dieser Leitung.");
                return;
            }
            const closest = closestWirePoint(view, {x, y});
            const index = view.getVertexIndex(closest);
            change(() => {
                const end = {id: id(), port: null};
                const vertices = diagram.layout.wires[wire.id] || [];
                const route = wireRoute(wire.id);
                diagram.topology.junctions.push(end.id);
                // Keep the new junction on the clicked segment, even off the grid.
                diagram.layout.junctions[end.id] = point(closest.x, closest.y, 1);
                diagram.topology.wires = diagram.topology.wires.filter(item => item.id !== wire.id);
                delete diagram.layout.wires[wire.id];
                delete diagram.layout.wire_routes[wire.id];
                connect(wire.start, end, vertices.slice(0, index), route);
                connect(end, wire.end, vertices.slice(index), route);
                if (pending) connect(pending, end, bends, routerForEvent(event));
                selected = end.id;
                placement = pending = null;
                bends = [];
            });
        });

        // Consume the whole keystroke before LeTTo's dialog handles Escape.
        let handlingEscape = false;
        function handleEscape(event) {
            if (event.key !== "Escape") return;
            const firstPress = event.type === "keydown" && !event.repeat;
            if (firstPress) handlingEscape = !cancel.disabled && event.composedPath().includes(section);
            if (!handlingEscape) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            if (firstPress) cancel.click();
            if (event.type === "keyup") handlingEscape = false;
        }

        if (editable) {
            window.addEventListener("keydown", handleEscape, true);
            window.addEventListener("keyup", handleEscape, true);
            stage.addEventListener("pointermove", updatePreview);
            stage.addEventListener("scroll", () => {
                if (partPreview) updatePreview();
            });
            for (const type of ["pointerleave", "pointercancel"]) stage.addEventListener(type, () => {
                previewPointer = null;
                updatePreview();
            });
            for (const type of ["keydown", "keyup"]) section.addEventListener(type, event => {
                if (!previewPointer || (event.key !== "Control" && event.key !== "Meta")) return;
                previewRouter = routerForEvent(event);
                updatePreview();
            });
        }
        stage.addEventListener("keydown", event => {
            if (!editable) return;
            const undoKey = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z";
            if (!undoKey && event.key !== "Delete") return;
            event.preventDefault();
            if (graph.hasActiveBatch("vertex-move")) return;
            if (undoKey) (event.shiftKey ? redo : undo).click();
            else remove.click();
        });
        if (editable) section.addEventListener("keydown", event => {
            if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
            const key = event.key.toLowerCase();
            const control = key === "r" ? rotate : key === "e" ? mirror : null;
            if (!control || control.disabled) return;
            event.preventDefault();
            if (!event.repeat) control.click();
        });
        const resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(stage);
        const lifecycle = new MutationObserver(() => {
            if (section.isConnected) return;
            lifecycle.disconnect();
            resizeObserver.disconnect();
            window.removeEventListener("keydown", handleEscape, true);
            window.removeEventListener("keyup", handleEscape, true);
            paper.remove();
        });
        lifecycle.observe(document.documentElement, {childList: true, subtree: true});
        setAllowed(allowed);
        draw();
        return {
            setAllowed,
            applyInputOutputs(reference) {
                inputOutputReference = reference;
                if (syncInputOutputs(diagram, reference)) {
                    selected = pending = placement = null;
                    bends = [];
                    draw();
                }
                return diagram;
            },
        };
    }

    async function openEditor(section, service, initial, allowed, editable, onChange, options) {
        section.textContent = "Schaltungseditor wird geladen …";
        try {
            const joint = await loadJoint(service);
            if (!section.isConnected) return;
            section.replaceChildren();
            return mount(section, joint, initial, allowed, editable, onChange, options);
        } catch (error) {
            section.textContent = error.message || "Schaltungseditor konnte nicht geöffnet werden.";
        }
    }

    return {empty, read, readPublicConfig, serviceBase, root, openEditor, kinds, componentPorts,
        node, numberInput, statusLine, button, symbolPreview, createBuildInfo,
        componentLimit, inputOutputKind, syncInputOutputs, scriptBuildHash: CIRCUIT_SCRIPT_COMMIT_HASH};
})();

function initPluginCircuit(dtoString, active) {
    const dto = JSON.parse(dtoString || "{}");
    const container = document.getElementById(dto.tagName + "_div");
    if (!container) return;
    const client = LeTToPluginClient;
    const service = LeTToCircuit.serviceBase(dto);
    const {starter, allowed} = LeTToCircuit.readPublicConfig(client.decodeJsonData(dto));
    const answer = client.bindAnswer("Circuit", container, dto.tagName, JSON.stringify(starter), Boolean(active));
    const saved = LeTToCircuit.read(answer.initial);
    const initial = saved || structuredClone(starter);
    const inputsChanged = LeTToCircuit.syncInputOutputs(initial, starter);
    if (active && (!saved || inputsChanged)) answer.set(JSON.stringify(initial));
    const section = LeTToCircuit.root(container);
    const editor = LeTToCircuit.node("div");
    const build = LeTToCircuit.node("details", {className: "circuit-build-details"});
    build.append(LeTToCircuit.node("summary", {textContent: "Build-Info"}), LeTToCircuit.createBuildInfo(service));
    section.append(editor, build);
    return LeTToCircuit.openEditor(editor, service, initial, allowed, Boolean(active),
        diagram => answer.set(JSON.stringify(diagram)), {inputOutputReference: starter});
}
