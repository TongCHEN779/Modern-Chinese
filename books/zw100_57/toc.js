(function(){var D=[["g","上卷"],["l","p001.html","1"],["l","p002.html","2"],["l","p003.html","3"],["l","p004.html","4"],["l","p005.html","5"],["l","p006.html","6"],["l","p007.html","7"],["l","p008.html","8"],["l","p009.html","9"],["l","p010.html","10"],["l","p011.html","11"],["g","中卷"],["l","p012.html","12"],["l","p013.html","13"],["l","p014.html","14"],["l","p015.html","15"],["l","p016.html","16"],["l","p017.html","17"],["l","p018.html","18"],["l","p019.html","19"],["l","p020.html","20"],["l","p021.html","21"],["l","p022.html","22"],["l","p023.html","23"],["l","p024.html","24"],["g","下卷"],["l","p025.html","25"],["l","p026.html","26"],["l","p027.html","27"],["l","p028.html","28"],["l","p029.html","29"],["l","p030.html","30"],["l","p031.html","31"],["l","p032.html","32"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
