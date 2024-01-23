$(window).load(function() {

	 $.ajax({
	  url: "/anomaly_blink/",
	  type: "GET",
	  cache: "false",
	  success: function(data) {
	  	console.log("working");
	  	var bool= data;
	  	console.log(bool);
	  	// console.log(bool["anamoly"]);
	  	if (data.data=="True"){
	  		$('#anomaly_read').css('background-color', 'red');

	  		var blink = function() {
    					$('#anomaly_read').animate({ opacity: '0'}, function(){
        				$(this).animate({ opacity: '1'}, blink);
    						});
						}

			blink();
	  		console.log("showww");
	  	}
	  	else {
	  		console.log("else part");
	  		document.getElementById("anomaly_read").disabled = true;
	      	$('#anomaly_read').css('display', 'none');
	  		
	  	}
     
	  },
	  error:function(xhr, ajaxOptions, thrownError) {
	      console.log("this is error");
	        console.log(xhr.status);
	        console.log(thrownError);
                
  		}

	});
});