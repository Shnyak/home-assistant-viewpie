class WallVisionCameraManager extends HTMLElement {
  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("A card configuration object is required");
    this._config = config;
    this._entryId = config.entry_id || "";
    this._cameraName = "";
    this._cameraUrl = "";
    this._cameraFullscreenUrl = "";
    this._cameraDecoder = "auto";
    this._cameraOptions = [];
    this._status = "";
    this._error = false;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const states = Object.values(hass?.states || {});
    const fullscreen = states.find(s => s.entity_id.startsWith("select.") &&
      s.attributes?.icon === "mdi:fullscreen" && Array.isArray(s.attributes?.options));
    const signature = JSON.stringify([fullscreen?.entity_id, fullscreen?.attributes?.options]);
    if (signature !== this._signature) {
      this._signature = signature;
      this._cameraOptions = fullscreen ? fullscreen.attributes.options.filter(x => x !== "Grid") : [];
      if (this._cameraName && !this._cameraOptions.includes(this._cameraName)) {
        this._cameraName = "";
        this._cameraUrl = "";
        this._cameraFullscreenUrl = "";
      }
      this._render();
    }
  }

  _el(tag, attrs = {}, value = "") {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([key, val]) => {
      if (key === "class") node.className = val;
      else if (key === "value") node.value = val;
      else node.setAttribute(key, val);
    });
    if (value) node.textContent = value;
    return node;
  }

  _field(label, input) {
    const wrap = this._el("label", {class:"field"});
    wrap.append(this._el("span", {}, label), input);
    return wrap;
  }

  _render() {
    if (!this._config) return;
    const root = this.shadowRoot || this.attachShadow({mode:"open"});
    root.replaceChildren();
    const style = this._el("style");
    style.textContent = `
      :host{display:block} ha-card{padding:16px} h2{font-size:1.25rem;margin:0 0 14px}
      .fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
      .field{display:flex;flex-direction:column;gap:5px;font-size:.9rem}
      input,select{box-sizing:border-box;width:100%;min-width:0;padding:10px;color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:6px}
      button{border:0;border-radius:6px;padding:10px 14px;cursor:pointer;background:var(--primary-color);color:var(--text-primary-color,#fff);font-weight:600}
      button:disabled{opacity:.45;cursor:not-allowed}.actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
      .muted{color:var(--secondary-text-color);font-size:.85rem}.status{margin-top:12px;white-space:pre-wrap}
      .error{color:var(--error-color)}.camera-list{margin:12px 0;padding-left:20px}
    `;
    const card=this._el("ha-card");
    card.append(this._el("h2",{},this._config.title || "Управление камерами WallVision"));
    card.append(this._el("p",{class:"muted"},"Добавление, редактирование, проверка RTSP и удаление камер WallVision. Изменение параметров камеры применяется сразу. Новую камеру добавьте в раскладку нужной панели."));
    card.append(this._el("p",{class:"muted"},"Автоматически заполняет свободные аппаратные слоты по имени камеры после явно выбранных Hardware-камер; Software всегда декодируется процессором. Hardware — приоритет аппаратного декодирования с автоматическим переходом на программное при ошибке. Отдельный основной поток в полноэкранном режиме также использует программное декодирование, чтобы не занимать слот сетки."));
    const fields=this._el("div",{class:"fields"});
    const select=this._el("select");
    select.append(this._el("option",{value:""},"Новая камера — добавить"));
    this._cameraOptions.forEach(name=>select.append(this._el("option",{value:name},name)));
    select.value=this._cameraName;
    select.addEventListener("change",async()=>{
      this._cameraName=select.value; this._cameraUrl=""; this._cameraFullscreenUrl=""; this._cameraDecoder="auto";
      if(this._cameraName){
        try{
          const data={name:this._cameraName}; if(this._entryId)data.entry_id=this._entryId;
          const result=await this._hass.callWS({type:"call_service",domain:"viewpie",service:"get_camera",service_data:data,return_response:true});
          const camera=result?.response||result;
          this._cameraUrl=camera?.url||""; this._cameraFullscreenUrl=camera?.fullscreen_url||""; this._cameraDecoder=camera?.decoder||"auto";
          this._status="Параметры камеры загружены."; this._error=false;
        }catch(err){this._status="Не удалось загрузить параметры: "+(err?.message||err);this._error=true;}
      } else this._status="";
      this._render();
    });
    fields.append(this._field("Выбрать существующую камеру",select));
    const name=this._el("input",{placeholder:"например, side_gate",value:this._cameraName});
    name.value=this._cameraName;
    name.disabled=this._cameraOptions.includes(this._cameraName);
    name.addEventListener("input",()=>this._cameraName=name.value);
    fields.append(this._field("Имя камеры",name));
    const url=this._el("input",{placeholder:"rtsp://user:password@192.168.1.10/stream",value:this._cameraUrl});
    url.value=this._cameraUrl;
    url.addEventListener("input",()=>this._cameraUrl=url.value);
    fields.append(this._field("RTSP URL",url));
    const full=this._el("input",{placeholder:"Необязательно",value:this._cameraFullscreenUrl});
    full.value=this._cameraFullscreenUrl;
    full.addEventListener("input",()=>this._cameraFullscreenUrl=full.value);
    fields.append(this._field("RTSP URL для fullscreen",full));
    const decoder=this._el("select");
    [["auto","Автоматически (до лимита)"] ,["hardware","Аппаратное (при сбое — программное)"],["software","Программное декодирование"]].forEach(([value,label])=>decoder.append(this._el("option",{value},label)));
    decoder.value=this._cameraDecoder;
    decoder.addEventListener("change",()=>this._cameraDecoder=decoder.value);
    fields.append(this._field("Декодирование в сетке",decoder));
    card.append(fields);

    const actions=this._el("div",{class:"actions"});
    const existing=this._cameraOptions.includes(this._cameraName);
    const add=this._el("button",{},"Добавить камеру");
    add.disabled=existing; add.addEventListener("click",()=>this._manage("create")); actions.append(add);
    const update=this._el("button",{},"Сохранить изменения");
    update.disabled=!existing; update.style.background="var(--secondary-text-color)";
    update.addEventListener("click",()=>this._manage("update")); actions.append(update);
    const test=this._el("button",{},"Проверить RTSP");
    test.disabled=!existing; test.style.background="var(--secondary-text-color)";
    test.addEventListener("click",()=>this._manage("test")); actions.append(test);
    const remove=this._el("button",{},"Удалить камеру");
    remove.disabled=!existing; remove.style.background="var(--error-color)";
    remove.addEventListener("click",()=>this._manage("delete")); actions.append(remove);
    card.append(actions);
    card.append(this._el("div",{class:"status"+(this._error?" error":"")},this._status));
    root.append(style,card);
  }

  async _manage(operation) {
    const name=(this._cameraName||"").trim();
    if(!name||!this._hass){this._status="Укажите имя камеры.";this._error=true;this._render();return;}
    if(operation==="delete"&&!window.confirm(`Удалить камеру «${name}»? Если она используется в панелях, соответствующие ячейки будут очищены.`))return;
    if(operation!=="test"&&operation!=="delete"&&!(this._cameraUrl||"").trim()){
      this._status="Укажите RTSP URL камеры.";this._error=true;this._render();return;
    }
    this._status=operation==="test"?"Проверяю RTSP…":"Выполняю операцию…";this._error=false;this._render();
    try{
      const data={name};if(this._entryId)data.entry_id=this._entryId;
      if(operation==="test"){
        const result=await this._hass.callWS({type:"call_service",domain:"viewpie",service:"test_camera",service_data:data,return_response:true});
        const value=result?.response||result||{};
        this._status=value.ok?`RTSP доступен. Задержка: ${value.latency_ms??"—"} мс.`:`RTSP недоступен: ${value.error||"WallVision не подтвердил соединение"}`;
        this._error=!value.ok;
      }else{
        data.operation=operation;
        if(operation!=="delete"){data.url=this._cameraUrl.trim();data.fullscreen_url=this._cameraFullscreenUrl||"";data.decoder=this._cameraDecoder||"auto";}
        await this._hass.callService("viewpie","manage_camera",data);
        if(operation==="delete"){
          this._cameraOptions=this._cameraOptions.filter(item=>item!==name);
          this._cameraName="";this._cameraUrl="";this._cameraFullscreenUrl="";this._cameraDecoder="auto";
          this._status=`Камера «${name}» удалена. Использовавшиеся ячейки панелей очищены.`;
        }else{
          this._cameraOptions=[...new Set([...this._cameraOptions,name])];
          this._status=operation==="create"?`Камера «${name}» добавлена. Добавьте её в раскладку панели.`:`Камера «${name}» обновлена.`;
        }
      }
    }catch(err){this._status=`Операция не выполнена: ${err?.message||err}`;this._error=true;}
    this._render();
  }

  getCardSize(){return 4;}
  static getConfigElement(){return document.createElement("viewpie-card-config-editor");}
  static getStubConfig(){return {title:"Управление камерами"};}
}
if(!customElements.get("viewpie-camera-manager"))customElements.define("viewpie-camera-manager",WallVisionCameraManager);
window.customCards=window.customCards||[];
if(!window.customCards.some(card=>card.type==="viewpie-camera-manager"))window.customCards.push({
  type:"viewpie-camera-manager",name:"Управление камерами WallVision",
  description:"Отдельная карточка добавления, редактирования, проверки и удаления камер WallVision"
});
