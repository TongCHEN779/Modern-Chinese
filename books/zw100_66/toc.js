(function(){var D=[["l","p001.html","前言"],["g","中篇小说"],["l","p002.html","《二月》小引"],["l","p003.html","二月"],["l","p004.html","三姊妹"],["g","短篇小说"],["l","p005.html","疯人"],["l","p006.html","人鬼和他底妻的故事"],["l","p007.html","没有人听完她底哀诉"],["l","p008.html","死猫"],["l","p009.html","夜底怪眼"],["l","p010.html","别"],["l","p011.html","摧残"],["l","p012.html","希望"],["l","p013.html","为奴隶的母亲"],["g","诗歌散文"],["l","p014.html","秋风从西方来了"],["l","p015.html","战！"],["l","p016.html","血在沸"],["l","p017.html","诅咒"],["l","p018.html","人间杂记"],["l","p019.html","一个伟大的印象"],["l","p020.html","还乡记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
