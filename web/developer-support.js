class DeveloperSupport extends HTMLElement {
  connectedCallback() {
    if (this.firstElementChild) return;
    const template = document.getElementById("developerSupportTemplate");
    this.append(template.content.cloneNode(true));
  }
}

customElements.define("developer-support", DeveloperSupport);
