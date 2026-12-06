(function(){var D=[["l","p01.html","序言"],["l","p02.html","上篇　汉魏间学术思想之流变"],["l","p03.html","中篇　魏晋之政与清谈之起"],["l","p04.html","下篇　清谈思想初论"],["g","附录"],["l","p05.html","烽燧考"],["l","p06.html","汉唐精神"],["l","p07.html","论王霸义利之辨"],["l","p08.html","汉初之南北军"],["l","p09.html","升斗辨"],["l","p10.html","诗中之史"],["g","年表与题解"],["l","p11.html","贺昌群先生学术年表"],["l","p12.html","贺昌群和他的《魏晋清谈思想初论》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
