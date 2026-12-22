export const premiumCSS=`
.premium{--accent:#007d65;--primary-text-color:#142b31;--secondary-text-color:#526970;--card-background-color:#fff;--secondary-background-color:#edf4f5;--divider-color:#d4e2e4;--shadow:0 6px 24px #294b5b12;color:var(--primary-text-color);background:radial-gradient(ellipse at 85% 0%,#d1e8e8 0%,transparent 42%),#f2f6f7;border-radius:22px;max-width:1120px;padding:clamp(10px,2vw,24px);min-height:80vh;overflow:hidden;font-family:inherit}
.premium.dark{--accent:#45e6bc;--primary-text-color:#edf9f7;--secondary-text-color:#a6c4c2;--card-background-color:#0b2628;--secondary-background-color:#123638;--divider-color:#285253;--shadow:0 8px 26px #0005;background:radial-gradient(ellipse at 95% 0%,#15534d,transparent 45%),#06191b}
.premium section{min-width:0;background:linear-gradient(145deg,var(--card-background-color),var(--secondary-background-color));border-color:var(--divider-color);box-shadow:var(--shadow);border-radius:22px;padding:clamp(12px,2vw,22px);margin:14px 0}
.premium .hero{background:radial-gradient(ellipse at 85% 10%,#43b9a63d,transparent 65%),linear-gradient(140deg,var(--card-background-color),var(--secondary-background-color));border-color:var(--accent)}
.brand{display:flex;align-items:center;gap:12px;padding:8px 2px 18px}.brand>ha-icon{--mdc-icon-size:38px;color:var(--accent)}.brand b{font-size:clamp(18px,3vw,25px);letter-spacing:-.03em}.brand small{margin:2px 0}.brand>span{margin-left:auto;font-size:12px;color:var(--secondary-text-color)}
.premium .top select{width:0}.premium button,.premium input,.premium select{max-width:100%;border-radius:12px;padding:11px;background:var(--secondary-background-color);border-color:var(--divider-color);min-height:40px}.premium button:hover:not(:disabled){border-color:var(--accent)}.premium .primary,.premium .active{background:linear-gradient(135deg,#087d68,#075a50);color:#fff;border-color:#139980;box-shadow:0 4px 14px #07987c30}.premium.dark .primary,.premium.dark .active{background:linear-gradient(135deg,#145e51,#0b3836);border-color:#35d8b0;color:#eafff8}.premium nav{gap:7px;scrollbar-width:thin}.premium nav button{min-width:72px;min-height:65px}.premium nav ha-icon{--mdc-icon-size:23px}.premium h2{letter-spacing:-.035em;font-weight:700}.premium h3{font-size:19px;letter-spacing:-.02em}.premium .metric{background:var(--card-background-color);border:1px solid var(--divider-color);padding:12px;border-radius:15px;box-shadow:0 2px 6px #00000008;overflow-wrap:normal}.premium .metrics{grid-template-columns:repeat(auto-fit,minmax(min(145px,100%),1fr));gap:10px}.premium .metric strong{font-size:clamp(15px,2.4vw,20px);overflow-wrap:normal;word-break:normal}.premium .metric small{overflow-wrap:anywhere}.premium .big strong{font-size:clamp(25px,5vw,39px);letter-spacing:-.045em}.premium .urban-photo{width:min(54%,400px);filter:drop-shadow(0 10px 12px #0002)}.premium .bar{height:13px;background:var(--divider-color)}.premium .bar i{background:linear-gradient(90deg,#0da98a,#43e3b2);border-radius:16px}.premium .entity{padding:10px 8px;border-radius:12px;margin:5px 0;background:var(--card-background-color);border:1px solid var(--divider-color)}.premium .flat{background:transparent;border:0}.premium .trip-consumption strong{color:var(--accent)}.premium .trip-flow{grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);overflow-wrap:anywhere}.premium form,.premium form label{min-width:0;max-width:100%}.premium #temperature-form label,.premium #appearance-form>label{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.4fr)}.premium #temperature-form select,.premium #temperature-form input,.premium #appearance-form select{width:100%;min-width:0;max-width:100%}.paint-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:8px}.premium .paint{position:relative;display:grid;grid-template-columns:1fr;gap:3px;text-align:center;padding:6px;border:1px solid var(--divider-color);border-radius:14px;background:var(--card-background-color);cursor:pointer}.paint img{width:100%;height:auto}.paint input{position:absolute;top:6px;left:6px;min-height:0;accent-color:var(--accent)}.paint span{font-size:12px}.paint:has(input:checked){outline:2px solid var(--accent)}.soc-gauge{width:160px;height:160px;position:relative;margin:8px auto 20px}.soc-gauge svg{width:100%;height:100%}.soc-gauge>div{position:absolute;inset:0;display:grid;place-content:center;text-align:center}.soc-gauge strong{font-size:28px}.premium .dial{padding:18px;border:2px solid var(--accent);border-radius:60px;background:var(--card-background-color)}.premium .dial strong{color:var(--accent)}.premium .notice{color:var(--primary-text-color)}
@media(max-width:600px){.premium #temperature-form label,.premium #appearance-form>label{grid-template-columns:1fr;gap:5px}.premium .metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.premium .brand>span{display:none}.premium .hero-top{flex-wrap:wrap}.premium .hero-top .urban-photo{width:100%;max-width:350px;margin:auto}.premium .trip-card .hero-top{align-items:flex-start}.premium .trip-consumption{text-align:left}.premium .paint-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.premium .wrap{padding:8px}}
/* Transparent original cabin render, with telemetry-driven airflow. */
.premium .cabin-visual{position:relative;width:min(340px,96%);aspect-ratio:2/1;max-width:100%;margin:1px auto 4px;isolation:isolate;pointer-events:none}
.premium .cabin-photo{display:block;width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 6px 6px #19332c26)}
.premium.dark .cabin-photo{filter:drop-shadow(0 5px 7px #0007)}
.premium .cabin-fan{position:absolute;left:34.5%;top:50%;transform:translate(-50%,-50%);width:10.5%;aspect-ratio:1;display:grid;place-items:center;z-index:2;border-radius:50%;color:#e6eeed;background:#25343bd9;border:1px solid #d5e0e180;box-shadow:0 2px 6px #0005;transition:background .25s,color .25s,border-color .25s}
.premium .cabin-fan ha-icon{--mdc-icon-size:clamp(16px,5.5vw,25px)}
.premium .cabin-visual.running .cabin-fan{color:#c7ffed;background:#005b4ee8;border-color:#6bf6c9;box-shadow:0 0 11px #35efbca0}
.premium .cabin-visual.running .cabin-fan ha-icon{animation:mg-cabin-fan-spin 2.8s linear infinite}
.premium .cabin-visual .airflow{position:absolute;inset:0;opacity:0;transition:opacity .25s;z-index:1}
.premium .cabin-visual.running .airflow{opacity:1}
.premium .airflow-track{position:absolute;left:37%;width:43%;height:2.4%;border-radius:100px;background:linear-gradient(90deg,transparent 0%,#6bffeeb8 28%,#a7fff5 50%,#5aecc3b0 72%,transparent 100%);background-size:190% 100%;filter:drop-shadow(0 0 4px #28e6c6)}
.premium .airflow-track.upper{top:34%}.premium .airflow-track.lower{top:65%}
.premium .airflow-track::before,.premium .airflow-track::after{content:"";position:absolute;top:50%;width:7px;height:7px;border-top:2px solid #b7fff0;border-right:2px solid #b7fff0;transform:translateY(-50%) rotate(45deg);border-radius:1px}
.premium .airflow-track::before{left:28%}.premium .airflow-track::after{left:65%}
.premium .cabin-visual.running .airflow-track{animation:mg-cabin-airflow 2.1s linear infinite}
.premium .cabin-visual.running .airflow-track.lower{animation-delay:-.65s}
@keyframes mg-cabin-fan-spin{to{transform:rotate(360deg)}}
@keyframes mg-cabin-airflow{from{background-position:100% 0}to{background-position:-90% 0}}
@media(prefers-reduced-motion:reduce){.premium .cabin-visual.running .cabin-fan ha-icon,.premium .cabin-visual.running .airflow-track{animation:none}.premium .cabin-fan,.premium .cabin-visual .airflow{transition:none}}
/* Urban-specific approved portrait cutaway. The image is already exactly
   top-down. Never rotate it. Airflow shares the unrotated image coordinate plane. */
.premium .cabin-visual.urban-cabin{width:min(240px,72%);aspect-ratio:2/3;overflow:visible;margin:2px auto 10px}
.premium .urban-cabin .cabin-photo,.premium .urban-cabin .airflow{position:absolute;inset:0;width:100%;height:100%;transform:none}
.premium .urban-cabin .cabin-fan{left:0%;top:40%;width:clamp(22px,12%,30px)}
.premium .urban-cabin .cabin-fan ha-icon{--mdc-icon-size:clamp(14px,4vw,20px)}
/* Coordinates follow the two dashboard-side vents and the center vent.
   Short streams travel toward the front occupants, not across the entire cabin. */
.premium .urban-cabin .airflow-track{height:clamp(2px,.7%,4px);transform-origin:0 50%;background:linear-gradient(90deg,transparent 0%,#51d6d540 12%,#9effefdb 45%,#38d9c378 70%,transparent 100%);background-size:190% 100%;box-shadow:0 0 7px #3bf5d54d}
.premium .urban-cabin .airflow-track.upper{left:30%;top:32%;width:31%;transform:rotate(77deg)}
.premium .urban-cabin .airflow-track.center{left:50%;top:34%;width:25%;transform:rotate(90deg)}
.premium .urban-cabin .airflow-track.lower{left:70%;top:32%;width:31%;transform:rotate(103deg)}
.premium .urban-cabin .airflow-track::before,.premium .urban-cabin .airflow-track::after{width:5px;height:5px;box-shadow:none}
.premium .urban-cabin.running .airflow-track::before,.premium .urban-cabin.running .airflow-track::after{animation:mg-urban-air-particle 2.2s ease-in-out infinite}
.premium .urban-cabin.running .airflow-track::after{animation-delay:-1.1s}
.premium .urban-cabin.running .airflow-track.center{animation-delay:-.35s}
.premium .urban-cabin.running .airflow-track.center::before{animation-delay:-.4s}
.premium .urban-cabin.running .airflow-track.center::after{animation-delay:-1.5s}
.premium .urban-cabin.running .airflow-track.lower::before{animation-delay:-.75s}
.premium .urban-cabin.running .airflow-track.lower::after{animation-delay:-1.85s}
@keyframes mg-urban-air-particle{0%{left:7%;opacity:0}18%{opacity:1}78%{opacity:1}100%{left:91%;opacity:0}}
@media(prefers-reduced-motion:reduce){.premium .urban-cabin.running .airflow-track::before,.premium .urban-cabin.running .airflow-track::after{animation:none}}
/* Thermal direction uses MG reported mode, not the desired local setpoint. */
.premium .cabin-visual.running.thermal-heat .airflow-track{background:linear-gradient(90deg,transparent 0%,#ffb04b88 28%,#ffdf95 50%,#ff6538b8 72%,transparent 100%);background-size:190% 100%;filter:drop-shadow(0 0 5px #ff793a);box-shadow:none}
.premium .cabin-visual.running.thermal-heat .airflow-track::before,.premium .cabin-visual.running.thermal-heat .airflow-track::after{border-color:#ffe0a6}
.premium .cabin-visual.running.thermal-heat .cabin-fan{color:#fff3dc;background:#9c381d;border-color:#ffc47a;box-shadow:0 0 12px #ff8248aa}
.premium .cabin-visual.running.thermal-cool .airflow-track{background:linear-gradient(90deg,transparent 0%,#40c9fd88 28%,#c2fff8 50%,#2daaffb8 72%,transparent 100%);background-size:190% 100%;filter:drop-shadow(0 0 5px #31c3ff);box-shadow:none}
.premium .cabin-visual.running.thermal-cool .airflow-track::before,.premium .cabin-visual.running.thermal-cool .airflow-track::after{border-color:#d6ffff}
.premium .cabin-visual.running.thermal-cool .cabin-fan{color:#e1ffff;background:#075e86;border-color:#79dafa;box-shadow:0 0 12px #34bdf6aa}
.premium .cabin-visual.running.thermal-neutral .airflow-track{background:linear-gradient(90deg,transparent,#d1dce8c0,#f1f5f9,#8b9cafb0,transparent);background-size:190% 100%;filter:drop-shadow(0 0 4px #9caebd);box-shadow:none}
.premium .cabin-visual.running.thermal-neutral .airflow-track::before,.premium .cabin-visual.running.thermal-neutral .airflow-track::after{border-color:#eef3f8}
.premium .cabin-visual.running.thermal-neutral .cabin-fan{color:#e8eef5;background:#40505f;border-color:#bac8d7;box-shadow:0 0 9px #a0b0c088}
.premium .trip-summary .metric:last-child{grid-column:auto}.premium .trip-summary .metric strong{display:block}.premium .trip-summary .metric:last-child strong{font-size:clamp(14px,2.1vw,19px)}
 .premium .back-button{flex:0 0 44px;width:44px;height:44px;padding:8px;display:grid;place-items:center;color:var(--accent)}.premium .back-button ha-icon{--mdc-icon-size:24px}.premium #appearance-form input[name="back_path"]{width:100%;min-width:0;box-sizing:border-box}.premium .brand>div{min-width:0}
.premium .mg-logo{width:38px;height:38px;flex:0 0 38px;color:#52666e;filter:drop-shadow(0 1px 1px #ffffff60)}.premium.dark .mg-logo{color:#dce7e9;filter:drop-shadow(0 1px 2px #0008)}.premium .support-footer{border-top:1px solid var(--divider-color);margin:28px 4px 8px;padding:22px 10px 12px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:8px}.premium .support-footer b{font-size:15px}.premium .support-footer p{font-size:13px;color:var(--secondary-text-color);max-width:390px;margin:0 0 6px;line-height:1.55}.premium .support-footer small{margin-top:8px}.premium .coffee-link{display:inline-flex;align-items:center;justify-content:center;gap:9px;background:#ffdd00;color:#191919;text-decoration:none;border-radius:10px;padding:10px 18px;font-weight:700;min-height:44px;white-space:nowrap;max-width:100%;font-size:15px;box-shadow:0 2px 6px #0002}.premium .coffee-link ha-icon{--mdc-icon-size:24px}.premium .coffee-link:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.premium .coffee-link:has(.bmc-official:not([hidden])){background:transparent;padding:0;box-shadow:none}.bmc-official{width:205px;max-width:100%;height:auto}.bmc-official[hidden],.bmc-fallback[hidden],.photo-preview img[hidden]{display:none!important}.donation-message{width:min(100%,390px);border:1px solid var(--divider-color);border-radius:14px;padding:12px;display:grid;gap:8px;font-size:13px}.donation-message span{user-select:text}.paint-grid[hidden],.photo-editor[hidden]{display:none!important}.photo-editor{display:grid;gap:10px;min-width:0}.photo-editor input{max-width:100%;min-width:0}.photo-previews{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.photo-preview{border:1px solid var(--divider-color);border-radius:12px;padding:8px;text-align:center;overflow:hidden;font-size:12px}.photo-preview.light{background:#edf4f3;color:#223a3b}.photo-preview.dark{background:#0b2628;color:#edf9f7}.photo-preview-frame,.vehicle-photo-frame{aspect-ratio:472/258;overflow:hidden;display:grid;place-items:center;min-width:0}.photo-preview-frame img,.personal-photo{width:100%;height:100%;object-fit:contain;display:block}.vehicle-photo-frame{width:min(54%,400px);flex-shrink:0}.photo-editor input[type=range]{width:100%;accent-color:var(--accent)}@media(max-width:600px){.vehicle-photo-frame{width:100%;max-width:350px;margin:auto}}

.premium .status-warning{color:#d97706;font-weight:700}.premium.dark .status-warning{color:#fbbf24}.premium .entity:has(.status-warning){border-color:#d97706}.premium .entity:has(.control span) .entity-name{padding-block:5px;min-height:32px}.premium .entity-name ha-icon{--mdc-icon-size:18px;vertical-align:middle}

.premium .command-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 11px}
.premium .command-label{display:flex;flex:1;align-items:center;gap:10px;text-align:left;min-width:120px;padding:5px 0;white-space:normal}
.premium .command-label.flat{background:transparent;box-shadow:none;border:0}
.premium .command-copy{display:grid;gap:3px;min-width:0;line-height:1.28;overflow-wrap:anywhere}
.premium .command-icon{display:inline-grid;place-items:center;flex:0 0 42px;width:42px;height:42px;border-radius:13px;background:var(--secondary-background-color);color:var(--secondary-text-color);border:1px solid var(--divider-color)}
.premium .command-icon ha-icon{--mdc-icon-size:24px}
.premium .command-icon.good{background:#0d8c6b19;color:#08765e;border-color:#0d8c6b38}
.premium .command-icon.warning{background:#c57b181b;color:#9e540d;border-color:#c57b1838}
.premium.dark .command-icon.good{color:#5ce4c1}.premium.dark .command-icon.warning{color:#ffc477}
.premium .control-status{display:flex;gap:6px;align-items:center;font-size:12px;line-height:1.25;font-weight:650;margin:0;color:var(--secondary-text-color)}
.premium .control-status.good{color:#08765e}.premium .control-status.warning{color:#9e540d}
.premium.dark .control-status.good{color:#5ce4c1}.premium.dark .control-status.warning{color:#ffc477}
.premium .state-dot{width:7px;height:7px;flex-shrink:0;border-radius:50%;background:currentColor}
.premium .command-action{font-weight:650;min-width:86px;text-align:center;padding:10px 13px;white-space:normal;background:var(--secondary-background-color)}
.premium .command-action.good{border-color:#0d8c6b55}.premium .command-action.warning{border-color:#c57b1855}
.premium .setting-reported{margin:0;line-height:1.25;font-size:12px}
.premium .climate-command{width:100%;border:1px solid var(--divider-color);border-radius:14px;padding:12px;background:var(--card-background-color);flex-wrap:wrap}
.premium .climate-command .actions{justify-content:flex-end;flex:0 1 auto}
.premium [data-climate-apply][hidden]{display:none!important}
@media(max-width:500px){.premium .command-row{gap:7px}.premium .command-label{gap:7px;min-width:110px}.premium .command-icon{width:35px;height:35px;flex-basis:35px}.premium .command-icon ha-icon{--mdc-icon-size:21px}.premium .command-action{min-width:72px;padding:9px 10px}.premium .climate-command .actions{justify-content:flex-end}}

.premium .schedule.schedule-expanded{display:grid;grid-template-columns:minmax(0,1fr);align-items:stretch;gap:14px;padding:16px}
.premium .schedule-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.premium .schedule-name{min-width:0;display:grid;gap:5px;overflow-wrap:anywhere}
.premium .schedule-state.enabled{color:#08765e;font-weight:650}.premium.dark .schedule-state.enabled{color:#5ce4c1}
.premium .schedule-state.disabled{color:var(--secondary-text-color);font-weight:650}
.premium .schedule-time{flex-shrink:0;display:grid;gap:2px}
.premium .schedule-details{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
.premium .schedule-detail{display:flex;align-items:center;gap:8px;min-width:0;padding:9px;border:1px solid var(--divider-color);border-radius:11px;background:var(--card-background-color)}
.premium .schedule-detail>ha-icon{flex:0 0 21px;color:var(--secondary-text-color);--mdc-icon-size:20px}
.premium .schedule-detail>div{display:grid;gap:3px;min-width:0;line-height:1.28;overflow-wrap:anywhere}
.premium .schedule-detail small{font-size:11px;margin:0}
.premium .schedule-detail span{font-size:13px;font-weight:600}
.premium .schedule-detail.enabled>ha-icon,.premium .schedule-detail.enabled span{color:#08765e}
.premium.dark .schedule-detail.enabled>ha-icon,.premium.dark .schedule-detail.enabled span{color:#5ce4c1}
.premium .schedule-detail.disabled span{color:var(--secondary-text-color)}
.premium .schedule-conditions{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:12px;color:var(--secondary-text-color)}
.premium .schedule-conditions>span{display:flex;align-items:center;gap:5px}
.premium .schedule-conditions ha-icon{--mdc-icon-size:16px}
.premium .schedule-actions{justify-content:flex-end;flex-wrap:wrap}
@media(max-width:700px){.premium .schedule-details{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:380px){.premium .schedule-details{grid-template-columns:1fr}}

.premium .manual-temp-status{margin:0;font-size:12px;font-weight:600;color:var(--secondary-text-color);text-align:center}
.premium .manual-temp-status.success{color:#08765e}.premium.dark .manual-temp-status.success{color:#5ce4c1}
.premium .manual-temp-status.error{color:var(--error-color,#bb2929)}
.premium .manual-temp-status.pending{color:var(--secondary-text-color)}

/* Compact live state summary on the home page. Never present stale data as safe. */
.premium .home-safety{margin:0 0 15px}
.premium .home-safety-heading{display:flex;justify-content:space-between;align-items:baseline;gap:6px 12px;flex-wrap:wrap;margin:0 0 9px}
.premium .home-safety-heading h3{margin:0;font-size:16px}
.premium .home-safety-heading small{margin:0;font-size:11px;overflow-wrap:anywhere}
.premium .home-safety-stale{color:#965d15;font-weight:600}
.premium .home-safety-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(135px,100%),1fr));gap:8px}
.premium .home-safety-tile{min-width:0;padding:11px;border:1px solid var(--divider-color);border-radius:14px;background:var(--card-background-color);display:flex;flex-direction:column;gap:5px;overflow-wrap:anywhere}
.premium .home-safety-label{display:flex;align-items:center;gap:7px;min-width:0;font-size:12px;color:var(--secondary-text-color);font-weight:600}
.premium .home-safety-label ha-icon{--mdc-icon-size:20px;flex:none;color:var(--secondary-text-color)}
.premium .home-safety-tile strong{font-size:clamp(14px,2vw,17px);line-height:1.25;color:var(--primary-text-color)}
.premium .home-safety-tile small{font-size:11px;line-height:1.4;margin:0}
.premium .home-safety-tile.ok{border-color:#0d8c6b38;background:#0d8c6b0c}
.premium .home-safety-tile.ok strong,.premium .home-safety-tile.ok ha-icon{color:#08765e}
.premium .home-safety-tile.alert{border-color:#d9484866;background:#d9484810}
.premium .home-safety-tile.alert strong,.premium .home-safety-tile.alert ha-icon{color:#a62323}
.premium .home-safety-tile.attention{border-color:#c57b1855;background:#c57b1810}
.premium .home-safety-tile.attention strong,.premium .home-safety-tile.attention ha-icon{color:#965d15}
.premium.dark .home-safety-tile.ok strong,.premium.dark .home-safety-tile.ok ha-icon{color:#5ce4c1}
.premium.dark .home-safety-tile.alert strong,.premium.dark .home-safety-tile.alert ha-icon{color:#ff9797}
.premium.dark .home-safety-tile.attention strong,.premium.dark .home-safety-tile.attention ha-icon,.premium.dark .home-safety-stale{color:#ffc477}
@media(max-width:700px){.premium .home-safety-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:330px){.premium .home-safety-grid{grid-template-columns:1fr}}

.charge-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0}
.charge-fields label,.charge-fields input,.charge-fields select{min-width:0;width:100%;box-sizing:border-box}
.charge-fields .metric{padding:12px;border:1px solid var(--divider-color,#d7e2e2);border-radius:12px;background:var(--card-background-color,transparent);display:flex;flex-direction:column;gap:6px;overflow-wrap:anywhere}
.charge-row{padding:12px;border:1px solid var(--divider-color,#d7e2e2);border-radius:12px;margin:10px 0}
.charge-session-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin:2px 0 12px}
.charge-session-info{min-width:0;flex:1 1 145px;overflow-wrap:anywhere}
.charge-session-soc{text-align:right;white-space:nowrap;flex:0 0 auto}
.charge-session-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:12px 0}
.charge-session-metric{display:flex;flex-direction:column;gap:5px;min-width:0;padding:12px;border:1px solid var(--divider-color);border-radius:12px;background:var(--card-background-color);overflow-wrap:anywhere}
.charge-session-metric strong{font-size:clamp(16px,2.4vw,23px);line-height:1.2;font-variant-numeric:tabular-nums}
.charge-session-primary{border-color:var(--accent);background:var(--secondary-background-color)}
.charge-session-primary strong{color:var(--accent);font-size:clamp(20px,3vw,28px)}
@media(max-width:350px){.charge-session-metric{padding:9px}.charge-session-head{gap:6px}.charge-session-soc{text-align:left}}
.charge-row small{display:block;overflow-wrap:anywhere}
.charge-split{display:flex;height:8px;overflow:hidden;border-radius:6px;margin:10px 0}
.charge-split i{display:block;height:100%}
#charge-session-form details{padding:12px;border:1px solid var(--divider-color,#d7e2e2);border-radius:12px}
#charge-session-form summary{cursor:pointer}
#charge-form-status{overflow-wrap:anywhere;padding:4px 0}
@media(max-width:480px){.charge-fields{gap:7px}.charge-fields .metric{padding:8px}.charge-fields .metric strong{font-size:1.05rem}}

/* Charging ledger: separate equal-width groups, aligned filters and chart panels. */
.premium .charge-toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 12px}
.premium .charge-toolbar .actions{display:flex;flex-wrap:wrap;margin:0;gap:8px;align-items:center}
.premium .charge-toolbar button{min-height:40px;height:auto;white-space:nowrap}
.premium .charge-filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:end;gap:10px;margin:12px 0}
.premium .charge-filters.with-month{grid-template-columns:repeat(3,minmax(0,1fr))}
.premium .charge-filters label{display:flex;flex-direction:column;align-items:stretch;gap:5px;margin:0;min-width:0;font-size:12px}
.premium .charge-filters input,.premium .charge-filters select{display:block;width:100%;height:42px;min-width:0;margin:0;box-sizing:border-box}
.premium .charge-summary,.premium .charge-sources{grid-template-columns:repeat(3,minmax(0,1fr));align-items:stretch;gap:10px;margin:12px 0}
.premium .charge-fields .metric{display:flex;justify-content:flex-start;align-items:stretch;min-height:86px;padding:12px;gap:6px;min-width:0;margin:0}
.premium .charge-fields .metric small{margin:0;line-height:1.35;overflow-wrap:anywhere}
.premium .charge-fields .metric strong{margin:0;font-size:clamp(17px,2.1vw,23px);line-height:1.2;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.premium .charge-extra{grid-template-columns:1fr}
.premium .charge-source-title{margin-top:16px;font-size:14px}
.premium .charge-live{border:1px solid var(--divider-color);border-radius:14px;padding:12px;margin:12px 0;background:var(--secondary-background-color)}
.premium .charge-live.is-charging{border-color:var(--accent)}
.premium .charge-live-header{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.premium .charge-live-header>div{flex:1;min-width:140px}
.premium .charge-live-header>strong{font-variant-numeric:tabular-nums;color:var(--accent);white-space:normal}
.premium .charge-live-dot{width:9px;height:9px;border-radius:50%;background:var(--secondary-text-color);flex:none}
.premium .is-charging .charge-live-dot{background:#15b78c;box-shadow:0 0 0 4px #15b78c28}
.premium .charge-live-header small{margin-bottom:0}
.premium .charge-curve{margin-top:12px;min-width:0}
.premium .charge-curve-meta{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:4px 12px}
.premium .charge-plots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:8px}
.premium .charge-plot{min-width:0;padding:10px;border:1px solid var(--divider-color);border-radius:12px;background:var(--card-background-color);font-size:13px}
.premium .charge-chart{display:block;width:100%;height:auto;overflow:visible;margin-top:4px}
.premium .charge-chart-grid{stroke:var(--divider-color);stroke-width:1;opacity:.85}
.premium .charge-chart-labels{fill:var(--secondary-text-color);font-size:11px;font-variant-numeric:tabular-nums}
.premium .charge-curve-line{color:var(--accent)}
@media(max-width:680px){
 .premium .charge-summary{grid-template-columns:repeat(2,minmax(0,1fr))}
 .premium .charge-filters.with-month{grid-template-columns:repeat(2,minmax(0,1fr))}
 .premium .charge-filters.with-month label:first-child{grid-column:1/-1}
 .premium .charge-plots{grid-template-columns:1fr}
 .premium .charge-toolbar{justify-content:flex-start;gap:8px}
 .premium .charge-toolbar .actions{width:100%;gap:6px}
 .premium .charge-toolbar .actions button{flex:1;padding:8px 7px;white-space:normal}
 .premium .charge-fields .metric{padding:9px;min-height:78px}
 .premium .charge-fields .metric strong{font-size:18px}
 .premium .charge-sources .metric small{font-size:11px}
}
@media(max-width:360px){.premium .charge-sources{grid-template-columns:repeat(2,minmax(0,1fr))}.premium .charge-sources .metric:last-child{grid-column:1/-1}}

.premium .charge-station-fields{grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:680px){.premium .charge-station-fields{grid-template-columns:repeat(2,minmax(0,1fr))}.premium .charge-station-fields label:last-child{grid-column:1/-1}}

/* Compact charging navigation: one row on wide screens, two on small displays. */
.premium .charge-dashboard-header{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,auto) auto;grid-template-areas:"title period actions";align-items:center;gap:12px;margin:0 0 16px}
.premium .charge-dashboard-header h3{grid-area:title;margin:0;min-width:0;line-height:1.2}
.premium .charge-header-actions{grid-area:actions;display:flex;align-items:center;justify-content:flex-end;gap:8px;min-width:0}
.premium .charge-period-bar{grid-area:period;display:flex;align-items:center;justify-content:flex-start;gap:8px;min-width:0}
.premium .charge-period-select{flex:1;min-width:0;width:clamp(145px,19vw,210px)}
.premium .charge-period-select select{display:block;width:100%;height:42px;padding:8px 11px;min-width:0;white-space:nowrap}
.premium .charge-dashboard-header button,.premium .charge-overflow summary{min-height:42px;display:inline-flex;align-items:center;justify-content:center;gap:6px;white-space:nowrap}
.premium .charge-dashboard-header button{padding:9px 12px}
.premium .charge-dashboard-header ha-icon{--mdc-icon-size:18px;flex-shrink:0}
.premium .charge-overflow{position:relative;flex:none;margin:0;padding:0}
.premium .charge-overflow summary{width:42px;height:42px;box-sizing:border-box;list-style:none;padding:0;cursor:pointer;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:12px;color:var(--primary-text-color)}
.premium .charge-overflow summary::-webkit-details-marker{display:none}
.premium .charge-overflow summary:hover,.premium .charge-overflow[open] summary{border-color:var(--accent)}
.premium .charge-overflow summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.premium .charge-overflow-panel{position:absolute;right:0;top:calc(100% + 6px);z-index:20;min-width:175px;width:max-content;max-width:calc(100vw - 48px);padding:5px;border:1px solid var(--divider-color);border-radius:13px;background:var(--card-background-color);box-shadow:0 8px 24px #0003}
.premium .charge-overflow:not([open]) .charge-overflow-panel{display:none}
.premium .charge-overflow-panel button{display:flex;width:100%;justify-content:flex-start;text-align:left;background:transparent;border-color:transparent;border-radius:8px;padding:10px;gap:9px}
.premium .charge-overflow-panel button:hover{background:var(--secondary-background-color)}
.premium button.charge-filter-active{border-color:var(--accent);color:var(--accent)}
.premium #charge-filter-panel{border:1px solid var(--divider-color);border-radius:12px;padding:12px;margin:0 0 14px}
.premium .charge-filter-reset{justify-self:start;grid-column:1/-1}
.premium .charge-dashboard .charge-live:not(.is-charging):not(:has(.charge-curve)){padding:9px 12px;margin:0 0 12px}
.premium .charge-dashboard .charge-live:not(.is-charging) .charge-live-header>div{min-width:0}
.premium .charge-dashboard .charge-live:not(.is-charging) .charge-live-header b{font-size:13px;font-weight:500}
@media(max-width:740px){
 .premium .charge-dashboard-header{grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"title actions" "period period";gap:12px 8px;margin-bottom:12px}
 .premium .charge-period-bar{width:100%}
 .premium .charge-period-select{width:auto;flex:1}
 .premium .charge-dashboard-header button{padding:8px 10px}
 .premium .charge-overflow-panel{right:0}
}
@media(max-width:340px){
 .premium .charge-header-actions{gap:5px}
 .premium .charge-dashboard-header button{padding:8px}
 .premium .charge-overflow summary{width:38px}
 .premium .charge-dashboard-header h3{font-size:15px}
}

.premium .mg-chart{min-width:0}
.premium .mg-chart .charge-chart{width:100%;max-height:300px;cursor:crosshair;outline-offset:3px;touch-action:pan-y}
.premium .mg-chart-info{min-height:1.6em;padding:8px 10px;text-align:center;font-size:.86rem;color:var(--primary-text-color);font-variant-numeric:tabular-nums}
.premium .voltage-toolbar,.premium .trip-map-header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.premium .voltage-toolbar label{display:flex;align-items:center;gap:8px}
.premium .voltage-metrics{margin-bottom:12px}
.premium .trip-map-header h3{margin:0}
.premium .trip-map-header .actions{margin:0;gap:6px}
.premium .trip-map-header button{display:inline-flex;align-items:center;gap:6px}
.premium .trip-map-select{display:grid;grid-template-columns:1fr;gap:6px;margin-bottom:12px;width:100%;max-width:440px}
.premium .trip-map-select select{width:100%;max-width:100%}
.premium #map-host{margin-bottom:12px}
.premium .charge-receipt-first{display:grid;gap:10px;margin-bottom:8px}
.premium .charge-receipt-first .actions{display:flex;flex-wrap:wrap;align-items:center;gap:7px;margin:0}
.premium .ocr-language{display:flex!important;gap:6px;align-items:center;flex-wrap:wrap;font-size:12px}
.premium .ocr-language select{width:auto;min-width:102px;margin:0;max-width:100%}
.premium .charge-upload{position:relative;display:flex;align-items:center;justify-content:center;gap:10px;padding:20px 10px;border:1px dashed var(--primary-color);border-radius:12px;cursor:pointer}
.premium .charge-upload input{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer}
.premium .charge-upload:focus-within{outline:2px solid var(--primary-color)}
.premium .charge-ocr-status{padding:8px 10px;border-radius:8px}
.premium .charge-ocr-status:empty{display:none}
.premium .charge-ocr-status.success,.premium .ocr-found{border:1px solid #399c83!important}
.premium .charge-ocr-status.warning,.premium .ocr-missing{border:1px solid #e9a23b!important}
.premium .charge-full-field{grid-column:1/-1}
.premium .charge-observed{color:#e9a23b}
.premium .charge-fields label{min-width:0;display:flex;flex-direction:column;align-items:stretch;gap:6px}
.premium .charge-fields input,.premium .charge-fields select{box-sizing:border-box;width:100%;min-width:0}
.premium .charge-time-fields{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:500px){.premium .charge-time-fields{grid-template-columns:1fr}.premium .mg-chart .charge-chart{max-height:240px}}

.premium .charge-plot-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;min-height:32px;margin-bottom:4px}
.premium .soc-range-control{display:inline-flex;flex-wrap:nowrap;gap:2px;border:1px solid var(--divider-color);border-radius:9px;padding:2px;max-width:100%}
.premium .soc-range-control button{font-size:11px;line-height:1.2;padding:6px 8px;min-height:28px;border:0;border-radius:6px;white-space:nowrap;background:transparent}
.premium .soc-range-control button[aria-pressed=true]{color:var(--primary-color);background:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 14%,transparent);font-weight:700}
.premium .soc-range-control button:focus-visible{outline:2px solid var(--primary-color);outline-offset:1px}

.premium .safety-check{display:flex;align-items:center;gap:8px;flex-direction:row}
.premium .safety-check input{width:auto;min-width:16px;flex:none}
.premium .safety-delays{display:grid;gap:6px}
.premium .safety-delay{display:grid;grid-template-columns:minmax(0,1fr) 106px;align-items:center;gap:10px;padding:8px;border:1px solid var(--divider-color);border-radius:8px}
.premium .safety-delay label:last-child{display:flex;flex-direction:row;align-items:center;gap:5px}
.premium .safety-delay input[type=number]{width:65px}
.premium #safety-alerts-form details{padding:10px;border:1px solid var(--divider-color);border-radius:8px}
`;
