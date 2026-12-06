/* Shared configuration stylesheet. Delivered with the plugin scripts by LeTTo. */
var PluginConfigTheme = window.PluginConfigTheme || (window.PluginConfigTheme = (() => {
    function apply(root) {
        if (!root) return;
        root.classList.add('plugin-config');
        if (document.getElementById('plugin-config-theme')) return;
        const style = document.createElement('style');
        style.id = 'plugin-config-theme';
        // The repeated root class keeps these rules above the legacy per-plugin
        // styles regardless of which dialog installs its styles first.
        style.textContent = `
            .plugin-config.plugin-config {
                --cfg-bg: var(--ion-background-color, var(--cfg-fallback-bg, #fff));
                --cfg-fg: var(--ion-text-color, var(--cfg-fallback-fg, #222428));
                --cfg-toolbar: var(--ion-color-light, var(--cfg-fallback-toolbar, #f4f5f8));
                --cfg-border: var(--ion-color-light-shade, var(--cfg-fallback-border, #d7d8da));
                --cfg-muted: var(--ion-color-medium-shade, var(--cfg-fallback-muted, #636469));
                --cfg-accent: var(--ion-color-primary, #3880ff);
                --cfg-selected: var(--primary-20, color-mix(in srgb, var(--cfg-accent) 15%, var(--cfg-bg)));
                --cfg-danger: var(--ion-color-danger, #eb445a);
                font-family: var(--ion-font-family, Arial, sans-serif);
                color: var(--cfg-fg);
                color-scheme: light;
                gap: 8px;
            }
            .plugin-config.plugin-config[data-plugin-dark="true"] { color-scheme: dark; }
            .plugin-config.plugin-config :is(.tab-panels, .config-help, .shared-actions,
                .sql-editor-panels, .sql-config-help) {
                background: var(--cfg-bg);
                border: 1px solid var(--cfg-border);
                border-radius: 8px;
                box-shadow: 0 1px 3px rgb(0 0 0 / 5%);
            }
            .plugin-config.plugin-config :is(.tab-buttons, .settings-tabs, .sql-editor-tabs) {
                gap: 0;
                background: var(--cfg-toolbar);
                border-bottom: 1px solid var(--cfg-border);
                border-radius: 8px 8px 0 0;
            }
            .plugin-config.plugin-config :is(.tab-head-row, .shared-head-row,
                .help-head-row, .sql-help-heading) {
                background: var(--cfg-toolbar);
                border-radius: 6px;
                padding: 4px;
            }
            .plugin-config.plugin-config :is(.cfg-btn, .icon-btn, .tab-btn, .settings-tab),
            .plugin-config.plugin-config.sql-config button {
                font: inherit;
                color: var(--cfg-fg);
                background: var(--cfg-bg);
                border: 1px solid var(--cfg-border);
                border-radius: 4px;
                cursor: pointer;
            }
            .plugin-config.plugin-config .cfg-btn,
            .plugin-config.plugin-config.sql-config button { padding: 6px 12px; }
            .plugin-config.plugin-config :is(.tab-btn, .settings-tab),
            .plugin-config.plugin-config .sql-editor-tabs button {
                margin: 0;
                padding: 8px 14px;
                background: transparent;
                border: 0;
                border-bottom: 3px solid transparent;
                border-radius: 8px 8px 0 0;
            }
            .plugin-config.plugin-config :is(.tab-btn.active, .settings-tab[aria-selected="true"],
                .sql-editor-tabs button[aria-selected="true"]) {
                background: var(--cfg-selected);
                border-bottom-color: var(--cfg-accent);
            }
            .plugin-config.plugin-config :is(button, input, select, textarea):focus-visible {
                outline: 2px solid var(--cfg-accent);
                outline-offset: 2px;
            }
            .plugin-config.plugin-config :is(.cfg-btn, .icon-btn, .tab-btn, .settings-tab):hover:not(:disabled),
            .plugin-config.plugin-config.sql-config button:hover:not(:disabled) {
                background: var(--cfg-selected);
            }
            .plugin-config.plugin-config button:disabled {
                opacity: .5;
                cursor: not-allowed;
            }
            .plugin-config.plugin-config :is(input, select) { font: inherit; }
            .plugin-config.plugin-config :is(input:not([type="checkbox"]):not([type="radio"]):not([type="file"]), select, textarea.text-input) {
                color: var(--cfg-fg);
                background: var(--cfg-bg);
                border: 1px solid var(--cfg-border);
                border-radius: 4px;
                padding: 6px 8px;
            }
            .plugin-config.plugin-config :is(input[type="checkbox"], input[type="radio"]) {
                accent-color: var(--cfg-accent);
            }
            .plugin-config.plugin-config :is(.editor-box, .sql-editor, .output-box, .file-list) {
                border-color: var(--cfg-border);
                border-radius: 4px;
            }
            .plugin-config.plugin-config :is(.settings-section, .dataset-variable-section, .build-info) {
                background: var(--cfg-toolbar);
                color: var(--cfg-fg);
                border-color: var(--cfg-border);
            }
            .plugin-config.plugin-config :is(.split-handle, .dataset-variable-table th) {
                background: var(--cfg-toolbar);
                border-color: var(--cfg-border);
            }
            .plugin-config.plugin-config :is(.dataset-variable-table td, .dataset-variable-table th, .file-item, .action-divider) {
                border-color: var(--cfg-border);
            }
            .plugin-config.plugin-config :is(.file-help, .file-size, .dataset-variable-empty) { color: var(--cfg-muted); }
            .plugin-config.plugin-config .file-item:hover { background: var(--cfg-toolbar); }
            .plugin-config.plugin-config .file-item.selected {
                background: var(--cfg-selected);
                outline-color: var(--cfg-accent);
            }
            .plugin-config.plugin-config :is(.confirm-dialog, .sql-example-confirm) {
                background: var(--cfg-bg);
                color: var(--cfg-fg);
                border: 1px solid var(--cfg-border);
                border-radius: 8px;
            }
            .plugin-config.plugin-config .confirm-overwrite {
                color: var(--ion-color-danger-contrast, #fff);
                background: var(--cfg-danger);
                border-color: var(--cfg-danger);
            }
            .plugin-config.plugin-config .confirm-overwrite:hover:not(:disabled) {
                background: var(--ion-color-danger-shade, #cf3c4f);
            }
            .plugin-config.plugin-config .build-info.build-mismatch {
                border-color: var(--cfg-danger);
                background: color-mix(in srgb, var(--cfg-danger) 10%, var(--cfg-bg));
            }
            .plugin-config.plugin-config .build-mismatch-text { color: var(--cfg-danger); }
        `;
        document.head.appendChild(style);
    }
    return {apply};
})());
