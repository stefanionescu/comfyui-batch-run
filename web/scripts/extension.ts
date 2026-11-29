import { showText, startBatch } from '#web/batch';
import { TEXT } from '#web/text';

import { api } from '../../scripts/api.js';
import { app } from '../../scripts/app.js';

app.registerExtension({
    name: 'batch-run',
    actionBarButtons: [
        {
            icon: 'icon-[lucide--layers]',
            label: TEXT.label,
            tooltip: TEXT.tooltip,
            onClick: () => {
                startBatch(app, api);
            },
        },
    ],
    setup: () => {
        api.addCustomEventListener('batch-run.report', (event) => {
            // The run sends the lines of each group once the group ends.
            showText(app, (event.detail as { text: string }).text);
        });
    },
});
