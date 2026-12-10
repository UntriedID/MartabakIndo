import type { EditorView } from "@milkdown/kit/prose/view";
import { TextSelection } from "@milkdown/kit/prose/state";

function insertDiagram(view: EditorView) {
  const { state } = view;
  const { $to } = state.selection;
  const source = state.schema.text("flowchart LR\n  A[Mulai] --> B[Selesai]");
  const block = state.schema.nodes.code_block.create({ language: "mermaid" }, source);
  const replaceEmptyParagraph = $to.depth === 1
    && $to.parent.type === state.schema.nodes.paragraph
    && !$to.parent.content.size;
  const end = $to.depth ? $to.after(1) : $to.pos;
  const position = replaceEmptyParagraph ? $to.before(1) : end;
  const transaction = state.tr.replaceWith(position, end, block);
  view.dispatch(transaction.setSelection(TextSelection.create(transaction.doc, position + 1)).scrollIntoView());
  view.focus();
}

function insertFootnote(view: EditorView) {
  const { state } = view;
  const { $to } = state.selection;
  const { footnote_reference: reference, footnote_definition: definition, paragraph } = state.schema.nodes;
  const index = $to.index();
  if (!$to.parent.canReplaceWith(index, index, reference)) return;

  const usedLabels = new Set<string>();
  state.doc.descendants((node) => {
    if (node.type === reference || node.type === definition) {
      usedLabels.add(node.attrs.label);
    }
  });
  let number = 1;
  while (usedLabels.has(String(number))) number += 1;
  const label = String(number);
  const placeholder = "Isi catatan kaki";
  const transaction = state.tr.insert($to.pos, reference.create({ label }));
  const end = transaction.doc.content.size;
  transaction.insert(end, definition.create({ label }, paragraph.create(null, state.schema.text(placeholder))));
  view.dispatch(transaction.setSelection(TextSelection.create(transaction.doc, end + 2, end + 2 + placeholder.length)).scrollIntoView());
  view.focus();
}

export function insertTransclusionParagraph(view: EditorView, token: string) {
  const { state } = view;
  const { $to } = state.selection;
  const paragraphType = state.schema.nodes.paragraph;
  const block = paragraphType.create(null, state.schema.text(token));
  const trailing = paragraphType.create();
  const replaceEmptyParagraph = $to.depth === 1
    && $to.parent.type === paragraphType
    && !$to.parent.content.size;
  const end = $to.depth ? $to.after(1) : $to.pos;
  const position = replaceEmptyParagraph ? $to.before(1) : end;
  const transaction = state.tr.replaceWith(position, end, [block, trailing]);
  const cursor = Math.min(transaction.doc.content.size, position + block.nodeSize + 1);
  view.dispatch(transaction.setSelection(TextSelection.near(transaction.doc.resolve(cursor))).scrollIntoView());
  view.focus();
}

export interface InsertAction {
  key: string;
  label: string;
  icon: string;
  run: (view: EditorView) => void;
}

export function createInsertActions(
  openEmbedPicker?: ((onInsert: (token: string) => void) => void) | null,
): InsertAction[] {
  const actions: InsertAction[] = [
    {
      key: "footnote",
      label: "Catatan kaki",
      icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 5h16M4 10h10M4 19h7m6-6 2-2v9m-2 0h4"/></svg>',
      run: insertFootnote,
    },
    {
      key: "mermaid",
      label: "Diagram Mermaid",
      icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="9" width="6" height="6" rx="1"/><rect x="15" y="9" width="6" height="6" rx="1"/><path d="M9 12h6m-3-3 3 3-3 3"/></svg>',
      run: insertDiagram,
    },
  ];
  if (openEmbedPicker) {
    actions.push({
      key: "note-embed",
      label: "Sematkan catatan",
      icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h5M8 17h3"/></svg>',
      run(view) {
        openEmbedPicker((token) => insertTransclusionParagraph(view, token));
      },
    });
  }
  return actions;
}
