(function(){var D=[["l","p001.html","原乡人"],["l","p002.html","逝"],["l","p003.html","校长"],["l","p004.html","浮沉"],["l","p005.html","竹头庄"],["l","p006.html","山火"],["l","p007.html","新生"],["l","p008.html","同姓之婚"],["l","p009.html","奔逃"],["l","p010.html","复活"],["l","p011.html","假黎婆"],["l","p012.html","初恋"],["l","p013.html","烟楼"],["l","p014.html","苍蝇"],["l","p015.html","杨纪宽病友"],["l","p016.html","生与死"],["l","p017.html","野茫茫"],["l","p018.html","雨"],["l","p019.html","门"],["l","p020.html","夹竹桃"],["l","p021.html","“倒在血泊里的笔耕者”——台湾爱国作家钟理和"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
