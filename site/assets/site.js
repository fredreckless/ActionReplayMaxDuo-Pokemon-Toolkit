function toggleNav(b){var s=document.getElementById("side");var o=s.classList.toggle("open");b.setAttribute("aria-expanded",o);}
function toggleTheme(){var r=document.documentElement;var dark=r.dataset.theme?r.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches;r.dataset.theme=dark?"light":"dark";try{localStorage.setItem("theme",r.dataset.theme);}catch(e){}}
(function(){
  var q=document.getElementById("q"),res=document.getElementById("results");if(!q||!window.SITE_INDEX)return;
  function esc(s){return s.replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
  q.addEventListener("input",function(){
    var t=q.value.trim().toLowerCase();if(t.length<2){res.innerHTML="";res.classList.remove("show");return;}
    var words=t.split(/\s+/),hits=[];
    SITE_INDEX.forEach(function(p){var hay=(p.t+" "+p.d+" "+p.x).toLowerCase(),score=0;
      for(var i=0;i<words.length;i++){var k=hay.indexOf(words[i]);if(k<0){score=-1;break;}score+=(p.t.toLowerCase().indexOf(words[i])>=0?10:1);}
      if(score>0){var k=p.x.toLowerCase().indexOf(words[0]);var snip=k>=0?p.x.substr(Math.max(0,k-40),120):p.d;hits.push({p:p,s:score,n:snip});}});
    hits.sort(function(a,b){return b.s-a.s;});
    res.innerHTML=hits.slice(0,8).map(function(h){return '<a href="'+h.p.u+'"><b>'+esc(h.p.t)+'</b><span>'+esc(h.p.s)+'</span><small>'+esc(h.n)+'</small></a>';}).join("")||'<p class="none">Nothing found</p>';
    res.classList.add("show");});
  document.addEventListener("click",function(e){if(!res.contains(e.target)&&e.target!==q)res.classList.remove("show");});
})();
(function(){  /* a Copy button on every code box: copies just the code lines */
  var boxes=document.querySelectorAll(".codebox");
  for(var i=0;i<boxes.length;i++)(function(box){
    var pre=box.querySelector("pre.codes"),b=box.querySelector("button.copy");if(!pre||!b)return;
    b.addEventListener("click",function(){
      var text=pre.textContent.replace(/\s+$/,"")+"\n";
      function done(){b.textContent="Copied";setTimeout(function(){b.textContent="Copy"},1500);}
      function fallback(){var r=document.createRange();r.selectNodeContents(pre);var s=getSelection();s.removeAllRanges();s.addRange(r);
        try{document.execCommand("copy");done();}catch(e){b.textContent="Select and copy";}}
      if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done,fallback);}else fallback();
    });
  })(boxes[i]);
})();
(function(){  /* personal codes: a Trainer ID in, the encrypted AR code out (Datel's TEA, default keys) */
  var K=[0x7AA9648F,0x7FAE6994,0xC0EFAAD5,0x42712C57],D=0x9E3779B9;
  function enc(a,v){var s=0;for(var i=0;i<32;i++){s=(s+D)>>>0;
    a=(a+((((v<<4)+K[0])>>>0)^((v+s)>>>0)^(((v>>>5)+K[1])>>>0)))>>>0;
    v=(v+((((a<<4)+K[2])>>>0)^((a+s)>>>0)^(((a>>>5)+K[3])>>>0)))>>>0;}return [a,v];}
  function hex(n){return ("00000000"+n.toString(16).toUpperCase()).slice(-8);}
  var gens=document.querySelectorAll(".gen");
  for(var i=0;i<gens.length;i++)(function(g){
    var inp=g.querySelector("input"),pre=g.querySelector("pre.codes"),msg=g.querySelector(".genmsg");
    function upd(){var t=inp.value.trim();
      if(!/^\d{1,5}$/.test(t)||+t>65535){pre.textContent="(type your Trainer ID above)";msg.textContent=t?"A Trainer ID is a number from 0 to 65535.":"";return;}
      var a=parseInt(g.dataset.addr,16),v=(parseInt(g.dataset.base,16)|+t)>>>0,e=enc(a,v);
      pre.textContent=hex(e[0])+" "+hex(e[1]);msg.textContent="";}
    inp.addEventListener("input",upd);upd();
  })(gens[i]);
})();
