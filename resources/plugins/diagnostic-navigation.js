function sourceRange(source, location) {
    if (Number.isSafeInteger(location.line) && location.line > 0) {
        const lines = source.split(/(\r\n|\r|\n)/);
        const index = (location.line - 1) * 2;
        if (index >= lines.length) return null;
        const start = lines.slice(0, index).join('').length;
        return {start, end: start + lines[index].length, label: `Zu Zeile ${location.line}`};
    }

    // SQLite's statement bounds count Unicode code points. The DOM and Ace use UTF-16.
    const characters = Array.from(source);
    if (!Number.isSafeInteger(location.start) || !Number.isSafeInteger(location.end)
            || location.start < 0 || location.start >= location.end || location.end > characters.length) {
        return null;
    }
    const before = characters.slice(0, location.start).join('');
    const statement = characters.slice(location.start, location.end).join('');
    const line = before.split(/\r\n|\r|\n/).length;
    return {start: before.length, end: before.length + statement.length, label: `Zur SQL-Anweisung in Zeile ${line}`};
}

function editorPosition(source, offset) {
    const lines = source.slice(0, offset).split(/\r\n|\r|\n/);
    return {row: lines.length - 1, column: lines.at(-1).length};
}

export function appendDiagnosticLocation(output, location, source, getTarget) {
    const range = sourceRange(source, location);
    if (!range) return;

    const button = output.ownerDocument.createElement('button');
    button.type = 'button';
    button.textContent = range.label;
    button.addEventListener('click', () => {
        const {editor, textarea} = getTarget();
        const current = editor ? editor.getValue() : textarea?.value;
        if (current !== source) {
            button.disabled = true;
            button.textContent = 'Code geändert. Bitte erneut ausführen.';
            return;
        }
        const start = editorPosition(source, range.start);
        if (editor) {
            const end = editorPosition(source, range.end);
            const Range = window.ace.require('ace/range').Range;
            editor.focus();
            editor.gotoLine(start.row + 1, start.column, true);
            editor.selection.setRange(new Range(start.row, start.column, end.row, end.column));
        } else {
            textarea.focus();
            textarea.setSelectionRange(range.start, range.end);
            const style = window.getComputedStyle(textarea);
            const lineHeight = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
            textarea.scrollTop = start.row * lineHeight;
        }
    });
    output.append(output.ownerDocument.createElement('br'), button);
}
