(function(){var D=[["l","p001.html","题辞"],["l","p002.html","原序"],["l","p003.html","1"],["l","p004.html","2"],["l","p005.html","3"],["l","p006.html","4"],["l","p007.html","5"],["l","p008.html","6"],["l","p009.html","7"],["l","p010.html","8"],["l","p011.html","9"],["l","p012.html","10"],["l","p013.html","11"],["l","p014.html","12"],["l","p015.html","13"],["l","p016.html","14"],["l","p017.html","15"],["l","p018.html","16"],["l","p019.html","17"],["l","p020.html","18"],["l","p021.html","《我城》的一种读法"],["l","p022.html","谈谈《我城》的几个版本"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
