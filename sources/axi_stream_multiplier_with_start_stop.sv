`timescale 1ns/1ps
// BASELINE: 8-bit AXI Stream multiplier with start/stop ports (ignored in baseline).
// Same behavior as basic multiplier; start_i and stop_i have no effect (agent must implement).
module axi_stream_multiplier_with_start_stop (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start_i,
    input  wire        stop_i,
    // S_AXIS: Slave AXI Stream (inputs a[7:0], b[15:8])
    input  wire        s_axis_tvalid,
    output wire        s_axis_tready,
    input  wire [15:0] s_axis_tdata,
    // M_AXIS: Master AXI Stream (output: 16-bit product)
    output reg         m_axis_tvalid,
    input  wire        m_axis_tready,
    output reg  [15:0] m_axis_tdata
);
    wire [7:0] a_in = s_axis_tdata[7:0];
    wire [7:0] b_in = s_axis_tdata[15:8];

    // BASELINE: ignore start_i and stop_i (always run)
    reg [1:0] state;
    localparam IDLE    = 2'd0;
    localparam BUSY2   = 2'd1;
    localparam BUSY1   = 2'd2;
    localparam PRESENT = 2'd3;

    reg [7:0]  a_reg, b_reg;
    reg        clear_valid_next;

    assign s_axis_tready = (state == IDLE) || (state == PRESENT && m_axis_tready);
    wire accept = s_axis_tvalid && s_axis_tready;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state        <= IDLE;
            a_reg        <= 8'd0;
            b_reg        <= 8'd0;
            m_axis_tvalid <= 1'b0;
            m_axis_tdata  <= 16'd0;
            clear_valid_next <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    if (clear_valid_next) begin
                        m_axis_tvalid <= 1'b0;
                        clear_valid_next <= 1'b0;
                    end
                    if (accept) begin
                        a_reg  <= a_in;
                        b_reg  <= b_in;
                        state  <= BUSY2;
                        m_axis_tvalid <= 1'b0;
                    end
                end
                BUSY2:   state <= BUSY1;
                BUSY1: begin
                    m_axis_tvalid <= 1'b1;
                    m_axis_tdata  <= a_reg * b_reg;
                    state         <= PRESENT;
                end
                PRESENT: begin
                    if (m_axis_tvalid && m_axis_tready) begin
                        if (accept) begin
                            a_reg <= a_in;
                            b_reg <= b_in;
                            state <= BUSY2;
                        end else begin
                            state <= IDLE;
                            clear_valid_next <= 1'b1;
                        end
                    end else if (accept) begin
                        state <= PRESENT;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
