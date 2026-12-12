var LeTToCircuit = (() => {
    const grid = 10;
    const kinds = {
        resistor: ["Widerstand", "Ω", "M0 20H15 M15 12H45V28H15Z M45 20H60", 1000],
        capacitor: ["Kondensator", "F", "M0 20H26 M26 7V33 M34 7V33 M34 20H60", 0.000001],
        inductor: ["Spule", "H", "M0 20H10 A5 7 0 0 1 20 20 A5 7 0 0 1 30 20 A5 7 0 0 1 40 20 A5 7 0 0 1 50 20 H60", 0.001],
        diode: ["Diode", "", "M0 20H18 M18 8L40 20L18 32Z M40 8V32 M40 20H60"],
        voltage: ["Spannungsquelle", "V", "M0 20H14 M46 20H60 M14 20a16 16 0 1 0 32 0a16 16 0 1 0 -32 0 M18 20H26 M22 16V24 M34 20H42", 5],
        ground: ["Masse", "", "M30 0V15 M17 15H43 M21 21H39 M26 27H34"],
    };

    const empty = () => ({
        version: 1,
        topology: {components: [], junctions: [], wires: []},
        layout: {components: {}, junctions: {}, wires: {}},
    });
    function read(raw) {
        const circuit = LeTToPluginClient.parseJsonValue(raw);
        if (circuit?.version !== 1 || !Array.isArray(circuit.topology?.components)
                || !Array.isArray(circuit.topology?.junctions) || !Array.isArray(circuit.topology?.wires)) {
            return null;
        }
        circuit.layout ??= {};
        for (const key of ["components", "junctions", "wires"]) circuit.layout[key] ??= {};
        return circuit;
    }

    function node(tag, props = {}) {
        return Object.assign(document.createElement(tag), props);
    }

    function button(label, action) {
        const control = node("button", {type: "button", textContent: label});
        control.addEventListener("click", action);
        return control;
    }

    const library = new Map();
    function loadJoint(service) {
        if (!library.has(service)) {
            library.set(service, new Promise((resolve, reject) => {
                const script = node("script", {src: service + "/static/vendor/joint-4.3.5.min.js"});
                script.onload = () => resolve(window.joint);
                script.onerror = () => {
                    script.remove();
                    library.delete(service);
                    reject(new Error("JointJS konnte nicht geladen werden."));
                };
                document.head.append(script);
            }));
        }
        return library.get(service);
    }

    function styles() {
        if (document.getElementById("letto-circuit-style")) return;
        const style = node("style", {id: "letto-circuit-style", textContent: `
            .letto-circuit {
                --circuit-bg: var(--ion-background-color, var(--cfg-fallback-bg, #fff));
                --circuit-fg: var(--ion-text-color, var(--cfg-fallback-fg, #222428));
                --circuit-border: var(--cfg-fallback-border, #d7d8da);
                --circuit-toolbar: var(--cfg-fallback-toolbar, #f4f5f8);
                --circuit-accent: var(--ion-color-primary, #356be1);
                color: var(--circuit-fg);
                background: var(--circuit-bg);
                color-scheme: light;
                font: 14px/1.45 system-ui, sans-serif;
                min-width: 0;
            }
            .letto-circuit[data-plugin-dark="true"] { color-scheme: dark; }
            .letto-circuit :is(.circuit-tools, .circuit-fields, .circuit-tabs) {
                display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
                padding: 8px; background: var(--circuit-toolbar);
            }
            .letto-circuit .circuit-palette { display: flex; flex-wrap: wrap; gap: 6px; }
            .letto-circuit .circuit-fields label { display: inline-flex; gap: 5px; align-items: center; }
            .letto-circuit :is(button, input:not([type=checkbox])) {
                color: inherit; background: var(--circuit-bg); border: 1px solid var(--circuit-border);
                padding: 4px 8px; border-radius: 4px; font: inherit;
            }
            .letto-circuit button { cursor: pointer; }
            .letto-circuit button:disabled { opacity: .5; cursor: default; }
            .letto-circuit button[aria-pressed=true] {
                border-color: var(--circuit-accent); outline: 1px solid var(--circuit-accent);
            }
            .letto-circuit .circuit-stage {
                height: 370px; overflow: auto; border: 1px solid var(--circuit-border);
                background-image: radial-gradient(var(--circuit-border) 1px, transparent 1px);
                background-size: 10px 10px;
            }
            .letto-circuit .circuit-paper { line-height: 0; }
            .letto-circuit .circuit-paper svg { display: block; }
            .letto-circuit .circuit-status { margin: 4px 8px; min-height: 1.45em; }
            .letto-circuit .circuit-config-help { padding: 8px; background: var(--circuit-toolbar); }
            .letto-circuit .circuit-config-help summary { cursor: pointer; }
            .letto-circuit .circuit-config-help a { color: var(--circuit-accent); }
            .letto-circuit fieldset { margin: 4px 0; border: 1px solid var(--circuit-border); }
            .letto-circuit input[type=number] { width: 7em; }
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

    function mount(section, joint, initial, allowed, editable, onChange) {
        const graph = new joint.dia.Graph();
        const tools = node("div", {className: "circuit-tools"});
        const stage = node("div", {className: "circuit-stage"});
        const canvas = node("div", {className: "circuit-paper"});
        const status = node("p", {className: "circuit-status"});
        status.setAttribute("role", "status");
        stage.setAttribute("aria-label", "Schaltplan");
        stage.tabIndex = 0;
        stage.append(canvas);
        if (editable) section.append(tools);
        section.append(stage, status);

        const paper = new joint.dia.Paper({
            el: canvas, model: graph, gridSize: grid, clickThreshold: 4, moveThreshold: 2,
            interactive: view => editable && view.model.isElement() && !placement && !pending,
            defaultConnectionPoint: {name: "anchor"},
            cellViewNamespace: joint.shapes,
        });
        let diagram = initial;
        let placement = null;
        let selected = null;
        let pending = null;
        let bends = [];
        const undoStack = [];
        const redoStack = [];
        const id = () => "c" + Array.from(crypto.getRandomValues(new Uint32Array(2)), n => n.toString(36)).join("-");
        const same = (a, b) => a.id === b.id && a.port === b.port;
        const point = (x, y) => ({x: Math.max(0, Math.min(5000, Math.round(x / grid) * grid)),
                                   y: Math.max(0, Math.min(5000, Math.round(y / grid) * grid))});
        const stroke = "var(--circuit-fg)";
        const accent = "var(--circuit-accent)";
        const actions = new Map();

        const selection = () => diagram.topology.components.find(part => part.id === selected);
        const rotate = button("Drehen", () => change(() => {
            const pos = diagram.layout.components[selected] ??= {...graph.getCell(selected).position()};
            pos.rotation = ((pos.rotation || 0) + 90) % 360;
        }));
        const remove = button("Löschen", () => change(() => {
            const {topology, layout} = diagram;
            topology.components = topology.components.filter(part => part.id !== selected);
            topology.junctions = topology.junctions.filter(key => key !== selected);
            topology.wires = topology.wires.filter(wire => {
                if (wire.id !== selected && wire.start.id !== selected && wire.end.id !== selected) return true;
                delete layout.wires[wire.id];
                return false;
            });
            delete layout.components[selected];
            delete layout.junctions[selected];
            selected = null;
        }));
        const undo = button("Rückgängig", () => restore(undoStack, redoStack));
        const redo = button("Wiederholen", () => restore(redoStack, undoStack));
        const cancel = button("Abbrechen", () => {
            pending = placement = null;
            bends = [];
            refresh("Auswahl aufgehoben.");
        });
        const value = node("input", {type: "number", min: "0", max: "1e15", step: "any"});
        const valueLabel = node("label");
        const unit = node("span");
        valueLabel.append(unit, value);
        value.addEventListener("change", () => {
            const part = selection();
            if (!part || !value.checkValidity()) return;
            change(() => { part.value = value.value === "" ? null : value.valueAsNumber; });
        });

        const palette = node("div", {className: "circuit-palette"});
        if (editable) tools.append(palette, rotate, remove, undo, redo, cancel, valueLabel);

        function setAllowed(types) {
            if (!editable) return;
            palette.replaceChildren();
            actions.clear();
            for (const type of [...types.filter(type => Object.hasOwn(kinds, type)), "junction"]) {
                const control = button(type === "junction" ? "Knoten" : kinds[type][0], () => {
                    placement = placement === type ? null : type;
                    pending = null;
                    bends = [];
                    refresh();
                });
                actions.set(type, control);
                palette.append(control);
            }
            if (!actions.has(placement)) placement = null;
            refresh();
        }

        function refresh(message) {
            for (const [type, control] of actions) control.setAttribute("aria-pressed", String(placement === type));
            rotate.disabled = !selection();
            remove.disabled = !selected;
            undo.disabled = !undoStack.length;
            redo.disabled = !redoStack.length;
            cancel.disabled = !pending && !placement;
            const part = selection();
            const symbol = part && kinds[part.kind]?.[1];
            valueLabel.hidden = !symbol;
            value.disabled = !symbol;
            unit.textContent = symbol ? "Wert (" + symbol + ")" : "";
            value.value = part?.value ?? "";
            status.textContent = message || (pending ? "Zielanschluss, Leitung oder Knickpunkt wählen."
                : placement ? "Position im Raster wählen."
                : editable ? "Bauteil auswählen oder zwei Anschlüsse verbinden." : "Schreibgeschützte Ansicht");
            for (const cell of graph.getCells()) {
                const color = cell.id === selected ? accent : stroke;
                cell.attr((cell.isLink() || diagram.topology.junctions.includes(cell.id) ? "line" : "symbol") + "/stroke", color);
                if (cell.isElement()) {
                    for (const port of cell.getPorts()) {
                        const armed = pending && same(pending, {id: cell.id, port: port.id === "junction" ? null : port.id});
                        cell.portProp(port.id, "attrs/dot/stroke", armed ? accent : stroke);
                    }
                }
            }
        }

        function addPart(part, index) {
            if (!Object.hasOwn(kinds, part.kind)) return;
            const data = kinds[part.kind];
            const pos = diagram.layout.components[part.id] || {x: 40 + (index % 6) * 90, y: 40 + Math.floor(index / 6) * 70};
            const ports = part.kind === "ground" ? [["a", 30, 0]] : [["a", 0, 20], ["b", 60, 20]];
            const label = part.value == null ? data[0] : part.value + " " + data[1];
            const element = new joint.dia.Element({
                type: "circuit.Component", id: part.id, position: {x: pos.x, y: pos.y}, angle: pos.rotation || 0,
                size: {width: 60, height: 40},
                markup: [{tagName: "path", selector: "symbol"}, {tagName: "text", selector: "caption"}],
                attrs: {
                    symbol: {d: data[2], stroke, strokeWidth: 2, fill: "none", pointerEvents: "all"},
                    caption: {text: label, x: 30, y: 49, textAnchor: "middle", fill: stroke, fontSize: 12},
                },
                ports: {
                    groups: Object.fromEntries(ports.map(([key, x, y]) => [key, {
                        position: {name: "absolute", args: {x, y}},
                        markup: [{tagName: "circle", selector: "dot"}],
                        attrs: {dot: {r: 5, fill: "var(--circuit-bg)", stroke, strokeWidth: 1.5, cursor: editable ? "crosshair" : "default"}},
                    }])),
                    items: ports.map(([key]) => ({id: key, group: key})),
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
                    markup: [{tagName: "circle", selector: "dot"}],
                    attrs: {dot: {r: 4, fill: stroke, stroke, strokeWidth: 2, cursor: editable ? "crosshair" : "default"}},
                }}, items: [{id: "junction", group: "junction"}]},
            }));
        }

        function addWire(wire) {
            const end = ({id, port}) => ({id, port: port ?? "junction"});
            graph.addCell(new joint.shapes.standard.Link({
                id: wire.id, z: -1, source: end(wire.start), target: end(wire.end),
                vertices: diagram.layout.wires[wire.id] || [],
                attrs: {line: {stroke, strokeWidth: 2, targetMarker: null, sourceMarker: null},
                    wrapper: {strokeWidth: 12}},
            }));
        }

        function resize() {
            const extents = [...graph.getElements().map(cell => cell.getBBox().bottomRight()),
                ...Object.values(diagram.layout.wires).flat()];
            paper.setDimensions(Math.max(stage.clientWidth, 320, ...extents.map(p => p.x + 65)),
                Math.max(368, ...extents.map(p => p.y + 55)));
        }

        function draw() {
            graph.clear();
            diagram.topology.components.forEach(addPart);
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
            to.push(JSON.stringify(diagram));
            diagram = read(from.pop());
            selected = pending = placement = null;
            bends = [];
            onChange(diagram);
            draw();
        }

        function connect(start, end, vertices) {
            const wire = {id: id(), start, end};
            diagram.topology.wires.push(wire);
            if (vertices.length) diagram.layout.wires[wire.id] = vertices;
        }

        function finish(end) {
            if (!pending) {
                pending = end;
                refresh();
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
                connect(pending, end, bends);
                pending = null;
                bends = [];
            });
        }

        paper.on("blank:pointerclick", (_event, x, y) => {
            if (!editable) return;
            if (!placement) {
                if (pending && bends.length < 32) bends.push(point(x, y));
                selected = null;
                refresh();
                return;
            }
            const type = placement;
            const junction = type === "junction";
            if (junction ? diagram.topology.junctions.length >= 80 : diagram.topology.components.length >= 40) {
                refresh("Das Bauteil- oder Knotenlimit ist erreicht.");
                return;
            }
            change(() => {
                selected = id();
                if (junction) {
                    diagram.topology.junctions.push(selected);
                    diagram.layout.junctions[selected] = point(x, y);
                } else {
                    diagram.topology.components.push({id: selected, kind: type, value: kinds[type][3] ?? null});
                    diagram.layout.components[selected] = {...point(x - 30, y - 20), rotation: 0};
                }
                placement = null;
            });
        });

        paper.on("element:pointerdown", (view, event) => {
            if (editable && event.target.closest("[port]")) view.preventDefaultInteraction(event);
        });
        paper.on("element:pointerclick", (view, event) => {
            if (!editable) return;
            selected = view.model.id;
            const port = event.target.closest("[port]")?.getAttribute("port");
            if (port) {
                placement = null;
                finish({id: selected, port: port === "junction" ? null : port});
            } else refresh();
        });
        paper.on("element:pointerup", (view) => {
            if (!editable || pending || placement) return;
            const cell = view.model;
            const previous = diagram.layout.components[cell.id] || diagram.layout.junctions[cell.id];
            const pos = point(cell.position().x, cell.position().y);
            if (previous?.x === pos.x && previous?.y === pos.y) return;
            if (cell.position().x !== pos.x || cell.position().y !== pos.y) cell.position(pos.x, pos.y);
            change(() => {
                if (diagram.topology.junctions.includes(cell.id)) diagram.layout.junctions[cell.id] = pos;
                else diagram.layout.components[cell.id] = {...pos, rotation: cell.angle()};
            }, false);
            resize();
        });
        paper.on("link:pointerclick", (view, _event, x, y) => {
            if (!editable) return;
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
            const closest = view.getClosestPoint({x, y});
            const index = view.getVertexIndex(closest);
            change(() => {
                const end = {id: id(), port: null};
                const vertices = diagram.layout.wires[wire.id] || [];
                diagram.topology.junctions.push(end.id);
                diagram.layout.junctions[end.id] = point(closest.x, closest.y);
                diagram.topology.wires = diagram.topology.wires.filter(item => item.id !== wire.id);
                delete diagram.layout.wires[wire.id];
                connect(wire.start, end, vertices.slice(0, index));
                connect(end, wire.end, vertices.slice(index));
                if (pending) connect(pending, end, bends);
                selected = end.id;
                placement = pending = null;
                bends = [];
            });
        });

        stage.addEventListener("keydown", event => {
            if (!editable) return;
            if (event.key === "Escape") cancel.click();
            if (event.key === "Delete") remove.click();
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
                event.preventDefault();
                (event.shiftKey ? redo : undo).click();
            }
        });
        const resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(stage);
        const lifecycle = new MutationObserver(() => {
            if (section.isConnected) return;
            lifecycle.disconnect();
            resizeObserver.disconnect();
            paper.remove();
        });
        lifecycle.observe(document.documentElement, {childList: true, subtree: true});
        setAllowed(allowed);
        draw();
        return {setAllowed};
    }

    async function openEditor(section, service, initial, allowed, editable, onChange) {
        section.textContent = "Schaltungseditor wird geladen …";
        try {
            const joint = await loadJoint(service);
            if (!section.isConnected) return;
            section.replaceChildren();
            return mount(section, joint, initial, allowed, editable, onChange);
        } catch (error) {
            section.textContent = error.message || "Schaltungseditor konnte nicht geöffnet werden.";
        }
    }

    return {empty, read, root, openEditor, kinds, node, button};
})();

function initPluginCircuit(dtoString, active) {
    const dto = JSON.parse(dtoString || "{}");
    const container = document.getElementById(dto.tagName + "_div");
    if (!container) return;
    const client = LeTToPluginClient;
    const data = client.decodeJsonData(dto);
    const service = client.serviceBase("/plugincircuit", dto.serviceBase, dto.params?.serviceBase);
    const starter = LeTToCircuit.read(data.starter) || LeTToCircuit.empty();
    const answer = client.bindAnswer("Circuit", container, dto.tagName, JSON.stringify(starter), Boolean(active));
    const initial = LeTToCircuit.read(answer.initial) || starter;
    if (active && !LeTToCircuit.read(answer.initial)) answer.set(JSON.stringify(initial));
    const allowed = Array.isArray(data.allowed) ? data.allowed : Object.keys(LeTToCircuit.kinds);
    return LeTToCircuit.openEditor(LeTToCircuit.root(container), service, initial, allowed, Boolean(active),
        diagram => answer.set(JSON.stringify(diagram)));
}
