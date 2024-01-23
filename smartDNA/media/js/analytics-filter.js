$('#analytics-filter').on('submit', function (e) {
        
    e.preventDefault();
    document.getElementById("loaders").style.visibility='visible';
	var sku = document.getElementById("sku").value;
	var region = document.getElementById("region").value;
	var period = document.getElementById("period").value;
	  
	  $.ajax({
	  url: "/data_analytics/",
	  type: "POST",
	  data: {"sku": sku, "region": region, "period": period},
	  cache: "false",
	  dataType: "json",
	  success: function(data) {
	      console.log("This is working fine");
	      document.getElementById("L1+").innerHTML = String(data.L1_in);
	      document.getElementById("L1-").innerHTML = String(data.L1_out);
	      document.getElementById("L2+").innerHTML = String(data.L2_in);
	      document.getElementById("L2-").innerHTML = String(data.L2_out);
	      document.getElementById("M+").innerHTML = String(data.M_in);
	      document.getElementById("M-").innerHTML = String(data.M_out);
	      document.getElementById("RL1+").innerHTML = String(data.RL1_in);
	      document.getElementById("RL1-").innerHTML = String(data.RL1_out);
	      document.getElementById("RL2+").innerHTML = String(data.RL2_in);
	      document.getElementById("RL2-").innerHTML = String(data.RL2_out);
	      document.getElementById("NetM+").innerHTML = String(parseInt(data.M_in) - parseInt(data.M_out));
	      document.getElementById("Net1+").innerHTML = String(parseInt(data.L1_in) - parseInt(data.L1_out));
	      document.getElementById("Net1-").innerHTML = String(parseInt(data.RL1_in) - parseInt(data.RL1_out));
	      document.getElementById("Net2+").innerHTML = String(parseInt(data.L2_in) - parseInt(data.L2_out));
	      document.getElementById("Net2-").innerHTML = String(parseInt(data.RL2_in) - parseInt(data.RL2_out));
          document.getElementById("loaders").style.visibility='hidden';
	   },
	  error:function(xhr, ajaxOptions, thrownError) {
	      console.log("this is error");
	        console.log(xhr.status);
	        console.log(thrownError);
                $('#loaders').hide();
                $('#inner-analytics-table').show();
  

	   }
	  });
        
});
