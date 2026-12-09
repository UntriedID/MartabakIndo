import "../styles/upload.pcss";
import { mountAutosave } from "./autosave";
import { mountFileUpload } from "./files";
import { mountTagPicker } from "./tags";
import { mountWizard } from "./wizard";
import { mountWritingTools } from "./writing";

const form = document.querySelector<HTMLFormElement>("[data-upload-form]");
if (form) {
  mountWizard(form);
  mountTagPicker(form);
  mountFileUpload(form);
  mountWritingTools(form);
  mountAutosave(form);
}
