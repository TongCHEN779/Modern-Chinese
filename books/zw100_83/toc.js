(function(){var D=[["l","p001.html","至少看过这本书（再版序）"],["l","p002.html","写在书前"],["g","辑一"],["l","p003.html","辞乡"],["l","p004.html","西莲"],["l","p005.html","水丽"],["l","p006.html","舞展"],["l","p007.html","假期"],["l","p008.html","蔡官"],["l","p009.html","色阳"],["l","p010.html","新旧"],["g","辑二"],["l","p011.html","杀夫 一 几则新闻"],["l","p012.html","杀夫 二"],["l","p013.html","杀夫 三"],["l","p014.html","杀夫 四"],["l","p015.html","杀夫 五"],["l","p016.html","杀夫 六"],["l","p017.html","杀夫 七"],["l","p018.html","杀夫 八"],["l","p019.html","杀夫 九"],["l","p020.html","杀夫 十"],["g","附录"],["l","p021.html","附录 詹周氏杀夫"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
