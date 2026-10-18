import React, { Component, useLayoutEffect, useRef, useState } from 'react';
import { createRoot, Root } from 'react-dom/client';
import { BlockProvider, SceneNode, useBlock } from './bridge';
import { DesignedComponent, Empty, Button } from './components';
import './utilities.css';
import './design-system.css';
import { Checklist } from './bencho/checklist/Checklist';
import './bencho/checklist/Checklist.css';
import { FaqAccordion } from './bencho/faq-accordion/FaqAccordion';
import './bencho/faq-accordion/FaqAccordion.css';
import { FoldDropdown } from './bencho/fold-dropdown/FoldDropdown';
import './bencho/fold-dropdown/FoldDropdown.css';
import { LabelInput } from './bencho/label-input/LabelInput';
import './bencho/label-input/LabelInput.css';
import { TabBar } from './bencho/tab-bar/TabBar';
import './bencho/tab-bar/TabBar.css';
import { TreeView } from './bencho/tree-view/TreeView';
import './bencho/tree-view/TreeView.css';
import { CollapseSidebar } from './bencho/collapsing-sidebar/CollapseSidebar';
import './bencho/collapsing-sidebar/CollapseSidebar.css';
import { WorldClock } from './bencho/world-clock/WorldClock';
import './bencho/world-clock/WorldClock.css';
import { Timer } from './bencho/segment-timer/Timer';
import './bencho/segment-timer/Timer.css';
import { RangeSlider } from './bencho/range/RangeSlider';
import './bencho/range/RangeSlider.css';
import { Tags } from './bencho/tag-input/Tags';
import './bencho/tag-input/Tags.css';
import { Arrange } from './bencho/liq-arrange/Arrange';
import './bencho/liq-arrange/Arrange.css';
import { BillingCard } from './bencho/billing-card/BillingCard';
import './bencho/billing-card/BillingCard.css';
import { StackedBars } from './bencho/stacked-bars/StackedBars';
import './bencho/stacked-bars/StackedBars.css';
import { ResizablePanels } from './bencho/resizable-panels/ResizablePanels';
import './bencho/resizable-panels/ResizablePanels.css';
import { ToastStack } from './bencho/toast-stack/ToastStack';
import './bencho/toast-stack/ToastStack.css';
import './application-theme.css';

export const sourceMap: Record<string, { block: string; title: string; component: React.ComponentType<any> }> = {
  task_list: { block: 'checklist', title: 'Checklist', component: Checklist },
  interactive_checklist: { block: 'checklist', title: 'Checklist', component: Checklist },
  accordion_card: { block: 'faq-accordion', title: 'FAQ accordion', component: FaqAccordion },
  dropdown_select: { block: 'fold-dropdown', title: 'Dropdown', component: FoldDropdown },
  text_input: { block: 'label-input', title: 'Label input', component: LabelInput },
  tabs_card: { block: 'tab-bar', title: 'Tab bar', component: TabBar },
  segmented_control: { block: 'tab-bar', title: 'Tab bar', component: TabBar },
  file_tree: { block: 'tree-view', title: 'Tree view', component: TreeView },
  sidebar_navigation: { block: 'collapsing-sidebar', title: 'Collapsing sidebar', component: CollapseSidebar },
  timezone_clock: { block: 'world-clock', title: 'World clock', component: WorldClock },
  countdown_timer: { block: 'segment-timer', title: 'Segment timer', component: Timer },
  pomodoro_timer: { block: 'segment-timer', title: 'Segment timer', component: Timer },
  range_slider: { block: 'range', title: 'Range', component: RangeSlider },
  tag_input: { block: 'tag-input', title: 'Tag input', component: Tags },
  reorderable_list: { block: 'liq-arrange', title: 'Reorder list', component: Arrange },
  expense_breakdown: { block: 'billing-card', title: 'Billing card', component: BillingCard },
  budget_tracker: { block: 'billing-card', title: 'Billing card', component: BillingCard },
  bar_chart: { block: 'stacked-bars', title: 'Stacked bars', component: StackedBars },
  split_pane: { block: 'resizable-panels', title: 'Resizable panels', component: ResizablePanels },
  notification_center: { block: 'toast-stack', title: 'Toast stack', component: ToastStack },
};
const designedIds = ['text_block','rich_text','heading_card','callout_card','info_card','timeline_card','stepper_card','key_value_details','kpi_card','comparison_card','line_chart','area_chart','donut_chart','scatter_plot','progress_indicator','gauge_card','data_table','multiline_input','number_input','date_picker','time_picker','multi_select','checkbox_group','radio_group','form_container','calendar_month_view','calendar_day_view','calendar_event_card','reminder_card','kanban_board','notes_editor','search_results','filter_bar','product_card','product_comparison','shopping_cart','transaction_list','invoice_preview','pricing_comparison','confirmation_dialog','action_menu','file_list','file_upload','activity_feed','status_monitor','wizard_form','document_preview','profile_card','contact_list','schedule_agenda_overview','stopwatch','date_range_picker','time_tracking_sheet','top_navigation','command_palette','user_account_menu','resizable_grid','heatmap_chart','radar_chart','treemap_chart','cohort_table','pivot_table','metric_trend_grid','funnel_chart','image_gallery','audio_player','video_player','code_editor','markdown_editor','color_picker','rating_input','combobox_autocomplete','audit_log','permissions_matrix','bulk_action_toolbar','comment_thread','approval_queue','inline_editable_table','api_key_manager','feature_flag_manager'];
const diagramIds = ['diagram_viewer','diagram_editor','flowchart_diagram','sequence_diagram','state_diagram','er_diagram'];
const roots = new Map<HTMLElement, Root>();

class Boundary extends Component<{children: React.ReactNode}, {error: string}> {
  state = { error: '' };
  static getDerivedStateFromError(error: Error) { return { error: error.message }; }
  componentDidCatch(error: Error) { console.error('ACRE component error', error); }
  render() { return this.state.error ? <div className="acre-integration-error" role="alert">Unable to render this component: {this.state.error}</div> : this.props.children; }
}

function Source({ component: Block }: {component: React.ComponentType<any>}) {
  const { p, node, patch } = useBlock();
  const frame = useRef<HTMLDivElement>(null), inside = useRef<HTMLDivElement>(null);
  const extras = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(1);
  const requiredList = ({dropdown_select:'options',tabs_card:'tabs',segmented_control:'options',timezone_clock:'clocks',bar_chart:'values',notification_center:'notifications'} as any)[node.component_id];
  const empty = requiredList && !p[requiredList]?.length;
  useLayoutEffect(() => {
    let available = '', disposed = false;
    const fit = (force = false) => {
      const outer = frame.current, inner = inside.current;
      const block = inner?.firstElementChild as HTMLElement;
      if (disposed || !outer || !inner || !block) return;
      const stage = outer.closest('.library-stage') as HTMLElement;
      const next = `${outer.clientWidth}:${stage?.clientHeight ?? 0}`;
      // An opening accordion changes its height, not its available space. Never
      // rescale animated content in response to its own intermediate dimensions.
      if (!force && next === available) return;
      available = next;
      const width = block.offsetWidth || inner.scrollWidth;
      const height = block.offsetHeight || inner.scrollHeight;
      const extraHeight = extras.current?.offsetHeight || 0;
      setScale(Math.min(1, outer.clientWidth / Math.max(1, width), stage ? Math.max(100, stage.clientHeight - 48 - extraHeight) / Math.max(1, height) : 1));
    };
    fit();
    const ro = new ResizeObserver(() => fit());
    if (frame.current) ro.observe(frame.current);
    const stage = frame.current?.closest('.library-stage');
    if (stage) ro.observe(stage);
    document.fonts.ready.then(() => fit(true));
    return () => { disposed = true; ro.disconnect(); };
  }, [empty]);
  const key = node.component_id === 'reorderable_list' ? (p.items || []).map((t: any) => t.id).sort().join(':') : node.id;
  if (empty) return <div className="acre-ui"><Empty /></div>;
  return <div ref={frame} style={{ width: '100%' }}><div className="bencho-source" ref={inside} style={{ zoom: scale }}><Block key={key} /></div>
    <div ref={extras} style={{display:'flow-root'}}>
    {node.component_id === 'tabs_card' && <div className="acre-ui" role="tabpanel" style={{ padding: '16px 4px', color: 'var(--ink-3)' }}>{p.tabs?.find((t: any) => t.id === p.active_tab_id)?.content}</div>}
    {node.component_id === 'pomodoro_timer' && <div className="acre-ui acre-stack" style={{marginTop:12}}><div className="acre-row acre-wrap" style={{justifyContent:'center'}}>{[['work','Focus',p.work_minutes || 25],['break','Break',p.break_minutes || 5],['long_break','Long break',p.long_break_minutes || 15]].map(([phase,title,minutes]) => <Button key={phase} primary={(p.current_phase || 'work') === phase} onClick={() => patch({current_phase:phase,is_running:false,duration_minutes:minutes,total_seconds:Number(minutes)*60,remaining_seconds:Number(minutes)*60,session_count:phase === 'work' ? (p.session_count || 0)+1 : p.session_count})}>{title}</Button>)}</div><small style={{textAlign:'center'}}>Session {p.session_count || 0}</small></div>}
    </div>
  </div>;
}

function Block({node, preview}: {node: SceneNode; preview: boolean}) {
  const source = sourceMap[node.component_id];
  return <Boundary key={node.id}><BlockProvider node={node} preview={preview}><div className={source ? '' : 'acre-ui'} data-design-origin={source ? 'bencho-source' : 'bencho-system'} data-component-id={node.component_id}>
    {source ? <Source component={source.component} /> : <DesignedComponent kind={node.component_id} />}
  </div></BlockProvider></Boundary>;
}

function mount(node: SceneNode, container: HTMLElement, preview = false) {
  if (!sourceMap[node.component_id] && !designedIds.includes(node.component_id)) return false;
  let root = roots.get(container);
  if (!root) { root = createRoot(container); roots.set(container, root); }
  root.render(<Block node={node} preview={preview} />);
  return true;
}
function unmountWithin(container: HTMLElement) {
  for (const [element, root] of roots) if (element === container || container.contains(element)) { root.unmount(); roots.delete(element); }
}
function describe(id: string) {
  const s = sourceMap[id];
  return s ? { origin: 'bencho-source', block: s.block, title: s.title, url: `https://bencho.dev/blocks/${s.block}` } : { origin: diagramIds.includes(id) ? 'acre-diagram' : 'bencho-system', block: null, title: 'ACRE · Bencho design system', url: null };
}
const aliases = { stopwatch_timer: 'stopwatch', pomodoro_clock: 'pomodoro_timer', top_navbar: 'top_navigation', file_tree_viewer: 'file_tree', code_editor_card: 'code_editor', audit_log_viewer: 'audit_log', timesheet_table: 'time_tracking_sheet' };
(window as any).AcreComponents = {
  mount(node: SceneNode, container: HTMLElement, preview = false) { return mount({ ...node, component_id: (aliases as any)[node.component_id] || node.component_id }, container, preview); },
  unmountWithin, describe,
  componentIds: [...Object.keys(sourceMap), ...designedIds, ...diagramIds],
};
// Removed cards must release animation frames, observers and React event roots.
new MutationObserver(() => { for (const [element, root] of roots) if (!element.isConnected) { root.unmount(); roots.delete(element); } }).observe(document.documentElement, {childList: true, subtree: true});
