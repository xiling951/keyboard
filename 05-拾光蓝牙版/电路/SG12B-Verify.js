(function(){var a=api('getSource',{type:'compress'});
if(typeof a==='string')a=JSON.parse(a);
var counts={LIB:0,TRACK:0,HOLE:0,VIA:0,PAD:0};
(a.shape||[]).forEach(function(z){var k=z.split('~')[0];if(k in counts)counts[k]++;counts.PAD+=(z.match(/PAD~/g)||[]).length});
alert('SG12B counts '+JSON.stringify(counts));})();