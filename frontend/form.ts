export function csrfToken(form: HTMLFormElement): string {
  return form.querySelector<HTMLInputElement>('input[name="csrfmiddlewaretoken"]')?.value ?? "";
}
