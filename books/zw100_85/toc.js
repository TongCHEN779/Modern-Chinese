(function(){var D=[["l","p001.html","题词"],["l","p002.html","琼瑶作品集自序"],["l","p003.html","题记"],["l","p004.html","壹"],["l","p005.html","贰"],["l","p006.html","叁"],["l","p007.html","肆"],["l","p008.html","伍"],["l","p009.html","陆"],["l","p010.html","柒"],["l","p011.html","捌"],["l","p012.html","玖"],["l","p013.html","拾"],["l","p014.html","拾壹"],["l","p015.html","拾贰"],["l","p016.html","拾叁"],["l","p017.html","拾肆"],["l","p018.html","拾伍"],["l","p019.html","拾陆"],["l","p020.html","拾柒"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
