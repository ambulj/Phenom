// The phenom-obsidian theme. `astryx experimental theme editor` wrote this file once and never changes it again.
// The checked settings live in phenom-obsidian.settings.json and the generated phenom-obsidian.settings.ts;
// change them with `astryx experimental theme editor set phenom-obsidian ...`. Add your own changes below: they win over the settings.
import {defineTheme} from '@astryxdesign/core/theme';
import {phenomObsidianSettings} from './phenom-obsidian.settings';

export const phenomObsidianTheme = defineTheme({
  extends: phenomObsidianSettings,
  name: 'phenom-obsidian',
});
